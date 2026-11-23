"""Extract quotation data from vendor PDF files with a local LLM (Sprint 9).

Pipeline
    1. pypdf pulls the text layer out of the PDF (no OCR: scanned images are rejected).
    2. A LangChain chain sends the text to a free local model served by Ollama
       (default llama3.2:3b) and asks for a fixed JSON structure.
    3. The raw answers are cleaned with the same normalizer used for RFQ files,
       so "INR 97,350/-" becomes 97350 and "within 45 days of invoice" becomes NET 45.
    4. Every value is checked against the source text. A number the model returns
       that does not appear in the PDF is flagged as a possible hallucination.

A rule-based (regex) extractor also runs on every PDF. The two are merged field
by field ("hybrid" extraction): identifiers with a fixed shape (GSTIN, e-mail,
quote number, dates) prefer the regex result, while fields that need reading
comprehension (which total is final, what the payment sentence means) prefer the
LLM. A candidate that fails the source-text check is skipped. If Ollama is not
running, the regex result is used alone. `field_sources` records which method
supplied every value.
Nothing is written to the database here - saving is Sprint 10's job.
"""

from __future__ import annotations

import io
import os
import re
import time
from typing import Any, Optional

from pydantic import BaseModel, Field
from pypdf import PdfReader

from app.services.normalizer import (
    normalize_amount, normalize_date, normalize_days, normalize_payment_terms, normalize_quote_number,
)

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 6000  # keeps the prompt inside a small model's context window


class ExtractionError(Exception):
    """The PDF could not be read or contained no text."""


class LineItem(BaseModel):
    description: str = Field(description="Item description")
    quantity: Optional[str] = Field(None, description="Quantity as written")
    unit_price: Optional[str] = Field(None, description="Unit price as written")


class ExtractedQuote(BaseModel):
    """What we ask the model to fill in. Values are copied as written; cleaning happens later."""
    vendor_name: Optional[str] = Field(None, description="Company that issued the quotation (the seller, not the customer)")
    vendor_email: Optional[str] = Field(None, description="Seller email address")
    gst_number: Optional[str] = Field(None, description="Seller GSTIN, 15 characters")
    quote_number: Optional[str] = Field(None, description="Quotation / quote / reference number of this document")
    quote_date: Optional[str] = Field(None, description="Date of the quotation exactly as written")
    rfq_reference: Optional[str] = Field(None, description="Customer RFQ / enquiry reference if mentioned, e.g. RFQ-2026-017")
    total_amount: Optional[str] = Field(None, description="Final payable total including taxes, as written")
    payment_terms: Optional[str] = Field(None, description="Payment terms sentence as written")
    lead_time: Optional[str] = Field(None, description="Delivery / lead time as written")
    validity: Optional[str] = Field(None, description="How long the offer is valid, as written")
    line_items: list[LineItem] = Field(default_factory=list)


PROMPT = """You extract data from vendor quotations for a procurement system.
Read the quotation text and fill in the JSON fields. Rules:
- Copy values exactly as they appear in the text; do not calculate or convert anything.
- total_amount is the FINAL payable amount including tax (Grand Total / Amount Payable / total of INR ...).
- vendor_name is the company that SENT the quotation, not the customer.
- Use null for anything that is not in the text. Never invent values.

Quotation text:
\"\"\"
{text}
\"\"\""""


def pdf_to_text(data: bytes) -> tuple[str, int]:
    """Return (text, page_count). Raises ExtractionError for unusable files."""
    if len(data) > MAX_PDF_BYTES:
        raise ExtractionError("PDF is larger than 5 MB")
    if not data.startswith(b"%PDF"):
        raise ExtractionError("File is not a PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:  # pypdf raises many different error types
        raise ExtractionError(f"Could not read PDF: {exc}") from exc
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < 20:
        raise ExtractionError("PDF has no text layer (scanned image?) - OCR is not supported")
    return text, len(reader.pages)


def extract_with_llm(text: str) -> ExtractedQuote:
    """LangChain + Ollama structured output."""
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_ollama import ChatOllama

    llm = ChatOllama(model=OLLAMA_MODEL, base_url=OLLAMA_URL, temperature=0)
    chain = ChatPromptTemplate.from_template(PROMPT) | llm.with_structured_output(ExtractedQuote)
    return chain.invoke({"text": text[:MAX_TEXT_CHARS]})


# ---------- rule-based fallback ----------

def _find(patterns: list[str], text: str) -> Optional[str]:
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).strip()
    return None


def extract_with_rules(text: str) -> ExtractedQuote:
    """Regex extractor used when the LLM is unavailable. Handles common layouts only."""
    first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), None)
    return ExtractedQuote(
        vendor_name=first_line,
        vendor_email=_find([r"([\w.+-]+@[\w-]+\.[\w.]+)"], text),
        gst_number=_find([r"GSTIN[:\s]*([0-9A-Z]{15})"], text),
        quote_number=_find([r"Quot(?:ation|e)\s*(?:No|Number|#)\.?[:\s]*([A-Z0-9/_-]+)", r"Ref[:\s]*([A-Z0-9/_-]+)",
                            r"QUOTE\s*#\s*\n?([A-Z0-9/_-]+)"], text),
        quote_date=_find([r"(?:Quote\s*)?Date[:\s]*\n?([0-9./-]{8,10})", r"dated\s+([A-Za-z]+ \d{1,2}, \d{4})"], text),
        rfq_reference=_find([r"(RFQ-\d{4}-\d+)"], text),
        total_amount=_find([r"Grand Total\s*([\d,]+\.?\d*)", r"TOTAL \(Rs\.\)\s*([\d,]+)",
                            r"Amount Payable\s*\n?(INR [\d,]+/?-?)", r"total of (INR [\d,]+)"], text),
        payment_terms=_find([r"Payment(?: Terms)?[:\s]+([^\n.]+)", r"Terms\s*\n?([^\n]+)",
                             r"(Payment may be made within [^.]+)"], text),
        lead_time=_find([r"Delivery[:\s]+([^\n.]+)", r"Lead time\s*\n?([^\n]+)", r"deliver the goods in ([^.]+?) from"], text),
        validity=_find([r"[Vv]alid(?:ity| till)?[:\s]*(?:for\s*)?\n?([^\n.]+)", r"remains valid for ([^.]+?) from"], text),
    )


# ---------- checking and cleaning ----------

def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def check_against_source(raw: ExtractedQuote, text: str) -> list[dict[str, str]]:
    """Flag values that cannot be found in the PDF text (likely hallucinated)."""
    warnings = []
    # Compare amounts number-by-number. Joining all digits of the page into one
    # string let "AC-1 ... 9,000" falsely confirm an invented 19,000.
    numbers = {_digits(n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
    numbers |= {n[:-2] for n in numbers if len(n) > 2 and n.endswith("00")}  # 1,16,820.00 -> 116820
    lowered = text.lower()
    for field in ("quote_number", "total_amount", "gst_number"):
        value = getattr(raw, field)
        if not value:
            continue
        if field == "total_amount":
            probe = _digits(value)
            found = probe in numbers
        else:
            probe = value.lower()
            found = probe in lowered
        if probe and not found:
            warnings.append({"field": field, "message": f"'{value}' was not found in the PDF text - please verify"})
    if raw.vendor_name and raw.vendor_name.lower() not in lowered:
        warnings.append({"field": "vendor_name", "message": f"'{raw.vendor_name}' does not appear verbatim in the PDF"})
    return warnings


# Which extractor to trust first for each field.
RULES_FIRST = ("vendor_email", "gst_number", "quote_number", "quote_date", "rfq_reference")
LLM_FIRST = ("vendor_name", "total_amount", "payment_terms", "lead_time", "validity")


def _passes(field: str, value: Optional[str], text: str) -> bool:
    if not value:
        return False
    return not check_against_source(ExtractedQuote(**{field: value}), text)


def merge(llm: Optional[ExtractedQuote], rules: ExtractedQuote, text: str) -> tuple[ExtractedQuote, dict[str, str]]:
    """Pick each field from the preferred extractor, falling back when it is empty or unverifiable."""
    merged, sources = {}, {}
    for field in RULES_FIRST + LLM_FIRST:
        order = [("rules", rules), ("llm", llm)] if field in RULES_FIRST else [("llm", llm), ("rules", rules)]
        candidates = [(name, getattr(src, field)) for name, src in order if src is not None and getattr(src, field)]
        chosen = next(((n, v) for n, v in candidates if _passes(field, v, text)), candidates[0] if candidates else None)
        if chosen:
            sources[field], merged[field] = chosen
    merged["line_items"] = (llm.line_items if llm and llm.line_items else rules.line_items)
    return ExtractedQuote(**merged), sources


def normalise(raw: ExtractedQuote) -> dict[str, Any]:
    """Clean the raw strings into database-ready values."""
    gst = (raw.gst_number or "").replace(" ", "").upper() or None
    return {
        "vendor_name": " ".join(raw.vendor_name.split()) if raw.vendor_name else None,
        "vendor_email": raw.vendor_email,
        "gst_number": gst if gst and len(gst) == 15 else None,
        "quote_number": normalize_quote_number(raw.quote_number),
        "quote_date": normalize_date(raw.quote_date),
        "rfq_reference": raw.rfq_reference.strip().upper() if raw.rfq_reference else None,
        "total_amount": normalize_amount(raw.total_amount),
        "payment_terms": normalize_payment_terms(raw.payment_terms),
        "lead_time_days": normalize_days(raw.lead_time),
        "validity_days": normalize_days(raw.validity),
    }


def missing_field_warnings(clean: dict[str, Any]) -> list[dict[str, str]]:
    required = ("vendor_name", "quote_number", "total_amount")
    return [{"field": f, "message": f"{f} could not be extracted - required before saving"}
            for f in required if clean.get(f) in (None, "")]


def extract_quote(data: bytes, filename: str, use_llm: bool = True) -> dict[str, Any]:
    """Full pipeline. Returns raw and cleaned values, warnings and timing."""
    text, pages = pdf_to_text(data)
    started = time.perf_counter()
    model, llm_error = None, None
    llm_result: Optional[ExtractedQuote] = None
    if use_llm:
        try:
            llm_result = extract_with_llm(text)
            model = OLLAMA_MODEL
        except Exception as exc:  # Ollama down, model missing, invalid JSON...
            llm_error = f"{type(exc).__name__}: {exc}"[:300]
    rules_result = extract_with_rules(text)
    raw, sources = merge(llm_result, rules_result, text)
    method = "hybrid" if llm_result is not None else "rules"
    clean = normalise(raw)
    warnings = check_against_source(raw, text) + missing_field_warnings(clean)
    if llm_error:
        warnings.insert(0, {"field": "*", "message": f"Local LLM unavailable, used rule-based extraction ({llm_error})"})
    return {
        "source_file": filename,
        "pages": pages,
        "method": method,
        "model": model,
        "duration_ms": round((time.perf_counter() - started) * 1000),
        "text_preview": text[:1500],
        "raw": raw.model_dump(),
        "llm_raw": llm_result.model_dump() if llm_result else None,
        "field_sources": sources,
        "extracted": clean,
        "warnings": warnings,
    }
