"""RFQ management (Sprint 8): create requests for quotation, collect the quotes
that answer them, rank those quotes against each other and award the winner.

Not to be confused with /rfq (singular), which imports mock RFQ *response files*.
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.routes.rankings import load_quotes, weight_params
from app.security import get_current_user, get_tenant_db
from app.services.normalizer import normalize_payment_terms
from app.services.ranking import rank_quotes

router = APIRouter(prefix="/rfqs", tags=["RFQ Management"])
# Awarding is an approval step with its own permissions (admin, executive) - see main.py.
approvals = APIRouter(prefix="/rfqs", tags=["RFQ Management"])

STATUSES = ("draft", "open", "closed", "awarded", "cancelled")


class RFQItemIn(BaseModel):
    description: str = Field(..., min_length=2, max_length=300)
    quantity: int = Field(..., gt=0)
    unit: str = Field("nos", max_length=20)
    target_price: Optional[Decimal] = Field(None, gt=0, description="Expected unit price")


class RFQIn(BaseModel):
    rfq_number: str = Field(..., min_length=3, max_length=30)
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = None
    due_date: Optional[date] = None
    status: str = "open"
    items: list[RFQItemIn] = Field(..., min_length=1)
    vendor_ids: list[int] = Field(default_factory=list, description="Vendors invited to quote")

    @field_validator("rfq_number")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("status")
    @classmethod
    def valid_status(cls, v: str) -> str:
        if v not in ("draft", "open"):
            raise ValueError("a new RFQ must be 'draft' or 'open'")
        return v


class RFQQuoteIn(BaseModel):
    """A vendor's answer to this RFQ."""
    vendor_id: int = Field(..., gt=0)
    quote_number: str = Field(..., min_length=1, max_length=50)
    quote_date: Optional[date] = None
    total_amount: Decimal = Field(..., gt=0)
    payment_terms: Optional[str] = Field(None, max_length=100)
    lead_time_days: Optional[int] = Field(None, ge=0, le=365)
    validity_days: Optional[int] = Field(None, ge=0, le=365)


class StatusIn(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid(cls, v: str) -> str:
        if v not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        return v


class AwardIn(BaseModel):
    quote_id: int = Field(..., gt=0)


def _get_rfq(db: Session, rfq_id: int) -> dict:
    row = db.execute(
        text("SELECT id, rfq_number, title, description, status, due_date, awarded_quote_id, created_at "
             "FROM rfqs WHERE id = :id"), {"id": rfq_id},
    ).mappings().first()
    if row is None:
        raise not_found("RFQ", rfq_id)
    return dict(row)


@router.get("/")
def list_rfqs(db: Session = Depends(get_tenant_db)):
    """All RFQs with item, invitation and quote counts, newest first."""
    return db.execute(text("""
        SELECT r.id, r.rfq_number, r.title, r.status, r.due_date, r.awarded_quote_id,
               (SELECT COUNT(*) FROM rfq_items i WHERE i.rfq_id = r.id)        AS item_count,
               (SELECT COUNT(*) FROM rfq_invitations n WHERE n.rfq_id = r.id)  AS invited_count,
               (SELECT COUNT(*) FROM quotes q WHERE q.rfq_id = r.id)           AS quote_count,
               (SELECT COALESCE(SUM(i.quantity * i.target_price), 0)
                  FROM rfq_items i WHERE i.rfq_id = r.id)                      AS target_value,
               (SELECT MIN(q.total_amount) FROM quotes q WHERE q.rfq_id = r.id) AS lowest_quote,
               aw.vendor_name AS awarded_vendor
        FROM rfqs r
        LEFT JOIN quotes aq ON aq.id = r.awarded_quote_id
        LEFT JOIN vendors aw ON aw.id = aq.vendor_id
        ORDER BY r.created_at DESC, r.id DESC
    """)).mappings().all()


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_rfq(rfq: RFQIn, db: Session = Depends(get_tenant_db)):
    """Create an RFQ with its line items and invited vendors in one transaction."""
    if db.execute(text("SELECT 1 FROM rfqs WHERE rfq_number = :n"), {"n": rfq.rfq_number}).first():
        raise conflict(f"RFQ {rfq.rfq_number} already exists")
    for vid in set(rfq.vendor_ids):
        if db.execute(text("SELECT 1 FROM vendors WHERE id = :id"), {"id": vid}).first() is None:
            raise not_found("Vendor", vid)

    rfq_id = db.execute(
        text("INSERT INTO rfqs (rfq_number, title, description, status, due_date) "
             "VALUES (:rfq_number, :title, :description, :status, :due_date) RETURNING id"),
        rfq.model_dump(include={"rfq_number", "title", "description", "status", "due_date"}),
    ).scalar_one()
    for item in rfq.items:
        db.execute(
            text("INSERT INTO rfq_items (rfq_id, description, quantity, unit, target_price) "
                 "VALUES (:rfq_id, :description, :quantity, :unit, :target_price)"),
            {**item.model_dump(), "rfq_id": rfq_id},
        )
    for vid in set(rfq.vendor_ids):
        db.execute(text("INSERT INTO rfq_invitations (rfq_id, vendor_id) VALUES (:r, :v)"),
                   {"r": rfq_id, "v": vid})
    db.commit()
    return get_rfq(rfq_id, db)


@router.get("/{rfq_id}")
def get_rfq(rfq_id: int, db: Session = Depends(get_tenant_db)):
    """One RFQ with its items, invited vendors (and whether each has quoted) and quotes."""
    rfq = _get_rfq(db, rfq_id)
    rfq["items"] = db.execute(
        text("SELECT id, description, quantity, unit, target_price, quantity * target_price AS line_target "
             "FROM rfq_items WHERE rfq_id = :id ORDER BY id"), {"id": rfq_id},
    ).mappings().all()
    rfq["target_value"] = sum((i["line_target"] or 0) for i in rfq["items"])
    rfq["invited"] = db.execute(
        text("""SELECT v.id AS vendor_id, v.vendor_name,
                       EXISTS (SELECT 1 FROM quotes q WHERE q.rfq_id = n.rfq_id AND q.vendor_id = v.id) AS has_quoted
                FROM rfq_invitations n JOIN vendors v ON v.id = n.vendor_id
                WHERE n.rfq_id = :id ORDER BY v.vendor_name"""), {"id": rfq_id},
    ).mappings().all()
    return rfq


@router.patch("/{rfq_id}/status")
def set_status(rfq_id: int, body: StatusIn, db: Session = Depends(get_tenant_db)):
    """Open, close or cancel an RFQ. Use /award to mark it awarded."""
    rfq = _get_rfq(db, rfq_id)
    if body.status == "awarded":
        raise bad_request("Use POST /rfqs/{id}/award to award an RFQ", field="status")
    if rfq["status"] == "awarded":
        raise bad_request("An awarded RFQ cannot change status")
    db.execute(text("UPDATE rfqs SET status = :s WHERE id = :id"), {"s": body.status, "id": rfq_id})
    db.commit()
    return _get_rfq(db, rfq_id)


@router.post("/{rfq_id}/quotes", status_code=status.HTTP_201_CREATED)
def add_rfq_quote(rfq_id: int, quote: RFQQuoteIn, db: Session = Depends(get_tenant_db)):
    """Record a vendor's quotation against this RFQ. The vendor must have been invited."""
    rfq = _get_rfq(db, rfq_id)
    if rfq["status"] != "open":
        raise bad_request(f"RFQ is {rfq['status']}; quotes can only be added while it is open")
    invited = db.execute(text("SELECT 1 FROM rfq_invitations WHERE rfq_id = :r AND vendor_id = :v"),
                         {"r": rfq_id, "v": quote.vendor_id}).first()
    if not invited:
        raise bad_request("This vendor was not invited to the RFQ", field="vendor_id")
    number = quote.quote_number.strip().upper()
    if db.execute(text("SELECT 1 FROM quotes WHERE vendor_id = :v AND UPPER(quote_number) = :n"),
                  {"v": quote.vendor_id, "n": number}).first():
        raise conflict(f"Quote number {number} already exists for this vendor")
    row = db.execute(
        text("""INSERT INTO quotes (vendor_id, rfq_id, quote_number, quote_date, total_amount,
                                    payment_terms, lead_time_days, validity_days)
                VALUES (:vendor_id, :rfq_id, :quote_number, :quote_date, :total_amount,
                        :payment_terms, :lead_time_days, :validity_days)
                RETURNING id, vendor_id, rfq_id, quote_number, quote_date, total_amount,
                          payment_terms, lead_time_days, validity_days"""),
        {**quote.model_dump(), "rfq_id": rfq_id, "quote_number": number,
         "payment_terms": normalize_payment_terms(quote.payment_terms)},
    ).mappings().first()
    db.commit()
    return row


@router.get("/{rfq_id}/ranking")
def rank_rfq(rfq_id: int, weights: dict = Depends(weight_params), db: Session = Depends(get_tenant_db)):
    """Rank only the quotes that answer this RFQ (like-for-like comparison)."""
    rfq = _get_rfq(db, rfq_id)
    ranked = [r.as_dict() for r in rank_quotes(load_quotes(db, rfq_id), weights)]
    return {
        "rfq": rfq,
        "weights": weights,
        "recommended": ranked[0] if ranked else None,
        "results": ranked,
    }


@approvals.post("/{rfq_id}/award")
def award_rfq(rfq_id: int, body: AwardIn, user: dict = Depends(get_current_user), db: Session = Depends(get_tenant_db)):
    """Award the RFQ to one of its quotes and close it."""
    rfq = _get_rfq(db, rfq_id)
    if rfq["status"] in ("awarded", "cancelled"):
        raise bad_request(f"RFQ is already {rfq['status']}")
    owner = db.execute(text("SELECT rfq_id FROM quotes WHERE id = :q"), {"q": body.quote_id}).first()
    if owner is None or owner[0] != rfq_id:
        raise not_found("Quote for this RFQ", body.quote_id)
    db.execute(text("""UPDATE rfqs SET status = 'awarded', awarded_quote_id = :q,
                                      awarded_by = :u, awarded_at = CURRENT_TIMESTAMP WHERE id = :id"""),
               {"q": body.quote_id, "u": user["id"], "id": rfq_id})
    db.commit()
    return _get_rfq(db, rfq_id)
