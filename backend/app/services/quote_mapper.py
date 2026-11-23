"""Map AI-extracted quotation data onto existing database records (Sprint 10).

Decides, before anything is saved:
  * which vendor the PDF belongs to (GSTIN first, then a forgiving name match),
  * which RFQ it answers (from the reference printed in the PDF),
  * whether this quote number is already stored for that vendor.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

# Words that vendors add or drop freely: "Orion Systems Pvt Ltd" == "ORION SYSTEMS PRIVATE LIMITED"
LEGAL_SUFFIXES = {"pvt", "private", "ltd", "limited", "llp", "inc", "co", "company", "the"}


def name_key(name: Optional[str]) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", (name or "").lower()).split()
    return " ".join(w for w in words if w not in LEGAL_SUFFIXES)


def find_vendor(db: Session, name: Optional[str], gst: Optional[str]) -> tuple[Optional[dict], Optional[str]]:
    """Return (vendor row, how it matched) or (None, None)."""
    if gst:
        row = db.execute(text("SELECT id, vendor_name, gst_number FROM vendors WHERE UPPER(gst_number) = :g"),
                         {"g": gst.upper()}).mappings().first()
        if row:
            return dict(row), "gst_number"
    key = name_key(name)
    if key:
        for row in db.execute(text("SELECT id, vendor_name, gst_number FROM vendors")).mappings():
            if name_key(row["vendor_name"]) == key:
                return dict(row), "name"
    return None, None


def find_rfq(db: Session, reference: Optional[str]) -> Optional[dict]:
    if not reference:
        return None
    row = db.execute(text("SELECT id, rfq_number, title, status FROM rfqs WHERE UPPER(rfq_number) = :r"),
                     {"r": reference.strip().upper()}).mappings().first()
    return dict(row) if row else None


def quote_exists(db: Session, vendor_id: int, quote_number: Optional[str]) -> bool:
    if not quote_number:
        return False
    return db.execute(text("SELECT 1 FROM quotes WHERE vendor_id = :v AND UPPER(quote_number) = :q"),
                      {"v": vendor_id, "q": quote_number.upper()}).first() is not None


def build_mapping(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Describe what saving would do, so the reviewer can confirm it."""
    vendor, matched_by = find_vendor(db, data.get("vendor_name"), data.get("gst_number"))
    rfq = find_rfq(db, data.get("rfq_reference"))
    invited = False
    if vendor and rfq:
        invited = db.execute(text("SELECT 1 FROM rfq_invitations WHERE rfq_id = :r AND vendor_id = :v"),
                             {"r": rfq["id"], "v": vendor["id"]}).first() is not None
    return {
        "vendor": vendor,
        "vendor_matched_by": matched_by,
        "will_create_vendor": vendor is None,
        "rfq": rfq,
        "rfq_open": bool(rfq and rfq["status"] == "open"),
        "vendor_invited": invited,
        "duplicate_quote": bool(vendor and quote_exists(db, vendor["id"], data.get("quote_number"))),
    }
