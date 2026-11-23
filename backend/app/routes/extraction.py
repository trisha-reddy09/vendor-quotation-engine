"""AI extraction of vendor PDF quotations (Sprint 9). Preview only - nothing is saved."""

from pathlib import Path

import httpx
from fastapi import APIRouter, File, Query, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.errors import bad_request, not_found
from app.services.pdf_extractor import OLLAMA_MODEL, OLLAMA_URL, ExtractionError, extract_quote

router = APIRouter(prefix="/extraction", tags=["AI Extraction"])

SAMPLES_DIR = Path(__file__).resolve().parents[3] / "data" / "sample_pdfs"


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


async def _run(data: bytes, filename: str, use_llm: bool):
    try:
        # The LLM call blocks for several seconds; run it off the event loop.
        return await run_in_threadpool(extract_quote, data, filename, use_llm)
    except ExtractionError as exc:
        raise bad_request(str(exc), field="file") from exc


@router.post("/pdf")
async def extract_uploaded_pdf(
    file: UploadFile = File(..., description="Vendor quotation PDF (max 5 MB, must contain text)"),
    use_llm: bool = Query(True, description="Set false to use only the rule-based extractor"),
):
    """Upload a vendor PDF and get the quotation fields the AI found, cleaned and checked."""
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise bad_request(f"Expected a PDF, got {file.content_type}", field="file")
    return await _run(await file.read(), file.filename or "upload.pdf", use_llm)


@router.post("/samples/{filename}")
async def extract_sample_pdf(filename: str, use_llm: bool = Query(True)):
    """Run the extractor on one of the bundled sample PDFs."""
    if filename not in list_samples():  # also blocks path tricks such as ../../.env
        raise not_found("Sample PDF", filename)
    return await _run((SAMPLES_DIR / filename).read_bytes(), filename, use_llm)
