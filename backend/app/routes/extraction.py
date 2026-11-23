"""AI extraction of vendor PDF quotations.

Sprint 9: extract and preview.  Sprint 10: every run is logged, mapped to existing
vendors/RFQs, and a reviewer can correct the values and save them to PostgreSQL.
"""

import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.security import get_current_user, get_tenant_db
from app.services.normalizer import normalize_payment_terms, normalize_quote_number
from app.services.pdf_extractor import OLLAMA_MODEL, OLLAMA_URL, ExtractionError, extract_quote
from app.services.quote_mapper import build_mapping, find_rfq, find_vendor, quote_exists

router = APIRouter(prefix="/extraction", tags=["AI Extraction"])

SAMPLES_DIR = Path(__file__).resolve().parents[3] / "data" / "sample_pdfs"
LOG_COLUMNS = ("id, source_file, method, model, duration_ms, status, vendor_id, quote_id, rfq_id, "
               "vendor_created, corrected_fields, warnings, extracted_json, saved_json, created_at, saved_at, saved_by")


class ReviewedQuote(BaseModel):
    """Values confirmed (and possibly corrected) by the reviewer."""
    vendor_name: str = Field(..., min_length=2, max_length=150)
    vendor_email: Optional[EmailStr] = None
    gst_number: Optional[str] = Field(None, min_length=15, max_length=15)
    quote_number: str = Field(..., min_length=1, max_length=50)
    quote_date: Optional[date] = None
    rfq_reference: Optional[str] = Field(None, max_length=30)
    total_amount: Decimal = Field(..., gt=0)
    payment_terms: Optional[str] = Field(None, max_length=100)
    lead_time_days: Optional[int] = Field(None, ge=0, le=365)
    validity_days: Optional[int] = Field(None, ge=0, le=365)
    create_vendor: bool = Field(False, description="Create the vendor if no existing vendor matches")


def _json(value) -> str:
    return json.dumps(jsonable_encoder(value))


def _same(a, b) -> bool:
    """Equal after review? 116820 and "116820.00" count as the same amount."""
    if a in (None, "") and b in (None, ""):
        return True
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a).strip().upper() == str(b).strip().upper()


def _get_log(db: Session, log_id: int) -> dict:
    row = db.execute(text(f"SELECT {LOG_COLUMNS}, file_sha256 FROM extraction_logs WHERE id = :id"),
                     {"id": log_id}).mappings().first()
    if row is None:
        raise not_found("Extraction", log_id)
    return dict(row)


@router.get("/status")
def llm_status():
    """Is the local Ollama server reachable, and is the configured model installed?"""
    try:
        tags = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=3).json()
        models = [m["name"] for m in tags.get("models", [])]
        return {"ollama": "up", "model": OLLAMA_MODEL, "model_installed": OLLAMA_MODEL in models, "models": models}
    except Exception as exc:
        return {"ollama": "down", "model": OLLAMA_MODEL, "model_installed": False, "error": str(exc)[:200]}


@router.get("/samples")
def list_samples():
    """Sample vendor PDFs shipped with the project (see scripts/make_sample_pdfs.py)."""
    return sorted(p.name for p in SAMPLES_DIR.glob("*.pdf")) if SAMPLES_DIR.exists() else []


async def _run(data: bytes, filename: str, use_llm: bool, db: Session):
    try:
        # The LLM call blocks for several seconds; run it off the event loop.
        result = await run_in_threadpool(extract_quote, data, filename, use_llm)
    except ExtractionError as exc:
        raise bad_request(str(exc), field="file") from exc

    sha = hashlib.sha256(data).hexdigest()
    log_id = db.execute(
        text("""INSERT INTO extraction_logs (source_file, file_sha256, method, model, duration_ms,
                                             raw_json, extracted_json, warnings)
                VALUES (:f, :sha, :m, :model, :ms, CAST(:raw AS JSONB), CAST(:ext AS JSONB), CAST(:w AS JSONB))
                RETURNING id"""),
        {"f": filename, "sha": sha, "m": result["method"], "model": result["model"], "ms": result["duration_ms"],
         "raw": _json(result["raw"]), "ext": _json(result["extracted"]), "w": _json(result["warnings"])},
    ).scalar_one()
    db.commit()

    already = db.execute(text("SELECT id, quote_id FROM extraction_logs WHERE file_sha256 = :s AND status = 'saved'"),
                         {"s": sha}).mappings().first()
    result["extraction_id"] = log_id
    result["mapping"] = build_mapping(db, result["extracted"])
    result["mapping"]["already_imported"] = dict(already) if already else None
    return result


@router.post("/pdf")
async def extract_uploaded_pdf(
    file: UploadFile = File(..., description="Vendor quotation PDF (max 5 MB, must contain text)"),
    use_llm: bool = Query(True, description="Set false to use only the rule-based extractor"),
    db: Session = Depends(get_tenant_db),
):
    """Upload a vendor PDF and get the quotation fields the AI found, cleaned, checked and mapped."""
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise bad_request(f"Expected a PDF, got {file.content_type}", field="file")
    return await _run(await file.read(), file.filename or "upload.pdf", use_llm, db)


@router.post("/samples/{filename}")
async def extract_sample_pdf(filename: str, use_llm: bool = Query(True), db: Session = Depends(get_tenant_db)):
    """Run the extractor on one of the bundled sample PDFs."""
    if filename not in list_samples():  # also blocks path tricks such as ../../.env
        raise not_found("Sample PDF", filename)
    return await _run((SAMPLES_DIR / filename).read_bytes(), filename, use_llm, db)


@router.get("/logs")
def list_logs(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_tenant_db)):
    """Recent extraction runs with their outcome (previewed, saved or rejected)."""
    return db.execute(text(f"""
        SELECT l.id, l.source_file, l.method, l.model, l.duration_ms, l.status, l.vendor_created,
               l.corrected_fields, jsonb_array_length(l.warnings) AS warning_count,
               l.extracted_json ->> 'vendor_name' AS vendor_name_extracted,
               v.vendor_name, q.quote_number, r.rfq_number, l.created_at, l.saved_at
        FROM extraction_logs l
        LEFT JOIN vendors v ON v.id = l.vendor_id
        LEFT JOIN quotes q ON q.id = l.quote_id
        LEFT JOIN rfqs r ON r.id = l.rfq_id
        ORDER BY l.id DESC LIMIT :limit"""), {"limit": limit}).mappings().all()


@router.get("/{log_id}")
def get_log(log_id: int, db: Session = Depends(get_tenant_db)):
    log = _get_log(db, log_id)
    log.pop("file_sha256")
    return log


@router.post("/{log_id}/reject")
def reject_extraction(log_id: int, db: Session = Depends(get_tenant_db)):
    """Mark an extraction as rejected (e.g. wrong document). Nothing is saved."""
    log = _get_log(db, log_id)
    if log["status"] != "previewed":
        raise bad_request(f"Extraction is already {log['status']}")
    db.execute(text("UPDATE extraction_logs SET status = 'rejected' WHERE id = :id"), {"id": log_id})
    db.commit()
    return {"id": log_id, "status": "rejected"}


@router.post("/{log_id}/save", status_code=status.HTTP_201_CREATED)
def save_extraction(log_id: int, reviewed: ReviewedQuote, user: dict = Depends(get_current_user),
                    db: Session = Depends(get_tenant_db)):
    """Save reviewed values as a quote (and the vendor if new), linked to the RFQ it answers.

    Everything happens in one transaction: if any step fails, nothing is written.
    """
    log = _get_log(db, log_id)
    if log["status"] != "previewed":
        raise bad_request(f"Extraction is already {log['status']}")
    if db.execute(text("SELECT 1 FROM extraction_logs WHERE file_sha256 = :s AND status = 'saved'"),
                  {"s": log["file_sha256"]}).first():
        raise conflict("This PDF has already been imported")

    data = reviewed.model_dump()
    data["quote_number"] = normalize_quote_number(data["quote_number"])
    data["payment_terms"] = normalize_payment_terms(data["payment_terms"])
    actions = []

    # 1. vendor
    vendor, matched_by = find_vendor(db, data["vendor_name"], data["gst_number"])
    created = False
    if vendor is None:
        if not reviewed.create_vendor:
            raise bad_request("No matching vendor. Set create_vendor=true to add it.", field="vendor_name")
        vendor = dict(db.execute(
            text("""INSERT INTO vendors (vendor_name, contact_email, gst_number)
                    VALUES (:n, :e, :g) RETURNING id, vendor_name, gst_number"""),
            {"n": " ".join(data["vendor_name"].split()), "e": data["vendor_email"],
             "g": (data["gst_number"] or "").upper() or None},
        ).mappings().first())
        created = True
        actions.append(f"Created vendor {vendor['vendor_name']}")
    else:
        actions.append(f"Matched vendor {vendor['vendor_name']} by {matched_by.replace('_', ' ')}")

    # 2. RFQ
    rfq = find_rfq(db, data["rfq_reference"])
    if data["rfq_reference"] and rfq is None:
        raise not_found("RFQ", data["rfq_reference"])
    if rfq:
        if rfq["status"] != "open":
            raise bad_request(f"RFQ {rfq['rfq_number']} is {rfq['status']}; it no longer accepts quotes")
        inserted = db.execute(
            text("INSERT INTO rfq_invitations (rfq_id, vendor_id) VALUES (:r, :v) ON CONFLICT DO NOTHING RETURNING rfq_id"),
            {"r": rfq["id"], "v": vendor["id"]},
        ).first()
        if inserted:
            actions.append(f"Added {vendor['vendor_name']} to the invitation list of {rfq['rfq_number']}")
        actions.append(f"Linked quote to {rfq['rfq_number']}")

    # 3. quote
    if quote_exists(db, vendor["id"], data["quote_number"]):
        db.rollback()
        raise conflict(f"Quote {data['quote_number']} already exists for {vendor['vendor_name']}")
    quote = dict(db.execute(
        text("""INSERT INTO quotes (vendor_id, rfq_id, quote_number, quote_date, total_amount, payment_terms,
                                    lead_time_days, validity_days, source)
                VALUES (:vendor_id, :rfq_id, :quote_number, :quote_date, :total_amount, :payment_terms,
                        :lead_time_days, :validity_days, 'ai_pdf')
                RETURNING id, vendor_id, rfq_id, quote_number, quote_date, total_amount, payment_terms,
                          lead_time_days, validity_days, source"""),
        {**data, "vendor_id": vendor["id"], "rfq_id": rfq["id"] if rfq else None},
    ).mappings().first())
    actions.append(f"Saved quote {quote['quote_number']}")

    # 4. audit log - which values did the human change?
    proposed = jsonable_encoder(log["extracted_json"])
    final = jsonable_encoder({k: data[k] for k in proposed if k in data})
    corrected = sorted(k for k in final if not _same(final[k], proposed.get(k)))
    db.execute(
        text("""UPDATE extraction_logs SET status = 'saved', saved_at = CURRENT_TIMESTAMP, vendor_id = :v,
                       quote_id = :q, rfq_id = :r, vendor_created = :c, saved_json = CAST(:s AS JSONB),
                       corrected_fields = CAST(:cf AS JSONB), saved_by = :by
                WHERE id = :id"""),
        {"v": vendor["id"], "q": quote["id"], "r": rfq["id"] if rfq else None, "c": created,
         "s": _json(final), "cf": json.dumps(corrected), "by": user["id"], "id": log_id},
    )
    db.commit()
    return {"extraction_id": log_id, "vendor": vendor, "vendor_created": created, "rfq": rfq,
            "quote": quote, "corrected_fields": corrected, "actions": actions}
