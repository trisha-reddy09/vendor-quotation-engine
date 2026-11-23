"""Tests for PDF extraction that do not need Ollama (rule-based path, merging, checks)."""
from pathlib import Path

import pytest

from app.services.pdf_extractor import (
    ExtractedQuote, ExtractionError, check_against_source, extract_quote, merge, pdf_to_text,
)

SAMPLES = Path(__file__).resolve().parents[2] / "data" / "sample_pdfs"


def sample(name: str) -> bytes:
    path = SAMPLES / name
    if not path.exists():
        pytest.skip("run `python -m scripts.make_sample_pdfs` first")
    return path.read_bytes()


def test_rejects_non_pdf():
    with pytest.raises(ExtractionError, match="not a PDF"):
        pdf_to_text(b"hello world")


@pytest.mark.parametrize("name, quote_no, total, terms, lead", [
    ("technova_quotation.pdf", "TN-Q-2026-0871", 116820, "NET 30", 14),
    ("zenith_new_vendor_quote.pdf", "ZC-QT-0193", 123192, "NET 60", 7),
])
def test_rule_based_extraction_of_table_layouts(name, quote_no, total, terms, lead):
    result = extract_quote(sample(name), name, use_llm=False)
    data = result["extracted"]
    assert result["method"] == "rules"
    assert data["quote_number"] == quote_no
    assert data["total_amount"] == total
    assert data["payment_terms"] == terms
    assert data["lead_time_days"] == lead
    assert data["rfq_reference"] == "RFQ-2026-017"


def test_prose_letter_needs_reading_comprehension():
    data = extract_quote(sample("orion_offer_letter.pdf"), "orion", use_llm=False)["extracted"]
    assert data["payment_terms"] == "NET 45"   # "within 45 days of invoice"
    assert data["validity_days"] == 30         # "valid for one month"


def test_hallucinated_values_are_flagged():
    text = "Quotation No: Q-77\nGrand Total 1,16,820.00"
    raw = ExtractedQuote(quote_number="Q-99", total_amount="1,50,000")
    fields = {w["field"] for w in check_against_source(raw, text)}
    assert fields == {"quote_number", "total_amount"}


def test_merge_prefers_regex_for_ids_and_llm_for_meaning():
    text = "ACME Ltd\nQuotation No: AC-1\nPayment within 45 days of invoice\nGrand Total 9,000"
    llm = ExtractedQuote(vendor_name="ACME Ltd", quote_number="AC-1", payment_terms="Payment within 45 days of invoice",
                         total_amount="9,000")
    rules = ExtractedQuote(vendor_name="ACME Ltd", quote_number="AC-1", payment_terms="within 45", total_amount=None)
    merged, sources = merge(llm, rules, text)
    assert sources["quote_number"] == "rules"
    assert sources["payment_terms"] == "llm" and sources["total_amount"] == "llm"


def test_merge_skips_llm_value_that_fails_the_source_check():
    text = "Quotation No: AC-1\nGrand Total 9,000"
    llm = ExtractedQuote(total_amount="19,000")   # invented
    rules = ExtractedQuote(total_amount="9,000")
    merged, sources = merge(llm, rules, text)
    assert merged.total_amount == "9,000" and sources["total_amount"] == "rules"
