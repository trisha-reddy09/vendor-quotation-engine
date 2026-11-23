"""Vendor delivery history and the performance KPIs derived from it (Sprint 7)."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import conflict, not_found
from app.services.ranking import reliability_index
from app.security import get_tenant_db

router = APIRouter(tags=["Vendor Performance"])

PERF_SQL = """
    SELECT vendor_id, vendor_name, deliveries, on_time_rate, avg_delay_days, defect_rate
    FROM vendor_performance
"""


class DeliveryIn(BaseModel):
    """A purchase order delivered (or still open) by a vendor."""
    po_number: str = Field(..., min_length=2, max_length=50)
    quote_id: Optional[int] = Field(None, gt=0)
    order_date: date
    promised_date: date
    delivered_date: Optional[date] = None
    units_ordered: int = Field(..., gt=0)
    units_defective: int = Field(0, ge=0)
    notes: Optional[str] = Field(None, max_length=500)

    @model_validator(mode="after")
    def check_dates_and_units(self):
        if self.promised_date < self.order_date:
            raise ValueError("promised_date cannot be before order_date")
        if self.delivered_date and self.delivered_date < self.order_date:
            raise ValueError("delivered_date cannot be before order_date")
        if self.units_defective > self.units_ordered:
            raise ValueError("units_defective cannot exceed units_ordered")
        return self


def _with_index(row) -> dict:
    """Convert DECIMAL columns to floats and add the reliability index used by the ranking."""
    out = dict(row)
    for key in ("on_time_rate", "avg_delay_days", "defect_rate"):
        out[key] = None if out[key] is None else float(out[key])
    idx = reliability_index(out["on_time_rate"], out["defect_rate"])
    out["reliability_index"] = None if idx is None else round(idx, 1)
    return out


def _require_vendor(db: Session, vendor_id: int):
    if db.execute(text("SELECT 1 FROM vendors WHERE id = :id"), {"id": vendor_id}).first() is None:
        raise not_found("Vendor", vendor_id)


@router.get("/performance")
def list_performance(db: Session = Depends(get_tenant_db)):
    """KPIs for every vendor, most reliable first. Vendors without history come last."""
    rows = [_with_index(r) for r in db.execute(text(PERF_SQL)).mappings().all()]
    return sorted(rows, key=lambda r: -(r["reliability_index"] if r["reliability_index"] is not None else -1))


@router.get("/vendors/{vendor_id}/performance")
def vendor_performance(vendor_id: int, db: Session = Depends(get_tenant_db)):
    """On-time rate, average delay, defect rate and reliability index of one vendor."""
    row = db.execute(text(PERF_SQL + " WHERE vendor_id = :id"), {"id": vendor_id}).mappings().first()
    if row is None:
        raise not_found("Vendor", vendor_id)
    return _with_index(row)


@router.get("/vendors/{vendor_id}/deliveries")
def vendor_deliveries(vendor_id: int, db: Session = Depends(get_tenant_db)):
    """Delivery history of one vendor, newest first, with days late per order."""
    _require_vendor(db, vendor_id)
    return db.execute(
        text("""
            SELECT id, vendor_id, quote_id, po_number, order_date, promised_date, delivered_date,
                   units_ordered, units_defective, notes,
                   CASE WHEN delivered_date IS NULL THEN NULL
                        ELSE GREATEST(delivered_date - promised_date, 0) END AS days_late,
                   CASE WHEN delivered_date IS NULL THEN 'open'
                        WHEN delivered_date <= promised_date THEN 'on_time'
                        ELSE 'late' END AS status
            FROM deliveries WHERE vendor_id = :id
            ORDER BY order_date DESC
        """),
        {"id": vendor_id},
    ).mappings().all()


@router.post("/vendors/{vendor_id}/deliveries", status_code=status.HTTP_201_CREATED)
def add_delivery(vendor_id: int, delivery: DeliveryIn, db: Session = Depends(get_tenant_db)):
    """Record a delivery; the vendor's KPIs and ranking update immediately."""
    _require_vendor(db, vendor_id)
    if db.execute(text("SELECT 1 FROM deliveries WHERE po_number = :po"), {"po": delivery.po_number}).first():
        raise conflict(f"Purchase order {delivery.po_number} is already recorded")
    if delivery.quote_id is not None:
        owner = db.execute(text("SELECT vendor_id FROM quotes WHERE id = :q"), {"q": delivery.quote_id}).first()
        if owner is None or owner[0] != vendor_id:
            raise not_found("Quote for this vendor", delivery.quote_id)
    row = db.execute(
        text("""
            INSERT INTO deliveries (vendor_id, quote_id, po_number, order_date, promised_date, delivered_date,
                                    units_ordered, units_defective, notes)
            VALUES (:vendor_id, :quote_id, :po_number, :order_date, :promised_date, :delivered_date,
                    :units_ordered, :units_defective, :notes)
            RETURNING id, vendor_id, po_number, order_date, promised_date, delivered_date,
                      units_ordered, units_defective, notes
        """),
        {**delivery.model_dump(), "vendor_id": vendor_id},
    ).mappings().first()
    db.commit()
    return row
