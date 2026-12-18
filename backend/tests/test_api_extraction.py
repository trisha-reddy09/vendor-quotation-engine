"""AI extraction API with the rule-based path (no Ollama needed in CI)."""
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample_pdfs" / "zenith_new_vendor_quote.pdf"


@pytest.fixture(scope="module")
def extraction(client, auth):
    if not SAMPLE.exists():
        pytest.skip("sample PDFs missing")
    with SAMPLE.open("rb") as f:
        r = client.post("/extraction/pdf?use_llm=false", headers=auth["procurement"],
                        files={"file": (SAMPLE.name, f, "application/pdf")})
    assert r.status_code == 200, r.text
    return r.json()


def test_upload_extracts_and_maps(extraction):
    data, mapping = extraction["extracted"], extraction["mapping"]
    assert data["quote_number"] == "ZC-QT-0193" and data["total_amount"] == 123192
    assert mapping["will_create_vendor"] is True and mapping["rfq"]["rfq_number"] == "RFQ-2026-017"


def test_non_pdf_upload_is_rejected(client, auth):
    r = client.post("/extraction/pdf?use_llm=false", headers=auth["procurement"],
                    files={"file": ("notes.pdf", b"hello", "application/pdf")})
    assert r.status_code == 400


def test_save_creates_vendor_and_quote_once(client, auth, extraction):
    body = {**extraction["extracted"], "create_vendor": True, "validity_days": 40}
    saved = client.post(f"/extraction/{extraction['extraction_id']}/save", headers=auth["procurement"], json=body)
    assert saved.status_code == 201, saved.text
    out = saved.json()
    assert out["vendor_created"] and out["quote"]["source"] == "ai_pdf"
    assert out["corrected_fields"] == ["validity_days"]
    again = client.post(f"/extraction/{extraction['extraction_id']}/save", headers=auth["procurement"], json=body)
    assert again.status_code == 400
    log = client.get(f"/extraction/{extraction['extraction_id']}", headers=auth["admin"]).json()
    assert log["status"] == "saved" and log["saved_by"] is not None


def test_sales_cannot_run_extraction(client, auth):
    assert client.post("/extraction/samples/sigma_quote_slip.pdf?use_llm=false", headers=auth["sales"]).status_code == 403
