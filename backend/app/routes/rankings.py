"""Ranking endpoints: score every quotation and recommend the best vendor."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import bad_request, conflict, not_found
from app.services.ranking import DEFAULT_WEIGHTS, normalise_weights, rank_quotes, rank_vendors
from app.security import get_tenant_db, require_feature

router = APIRouter(prefix="/rankings", tags=["Rankings"])

QUOTES_SQL = """
    SELECT q.id, q.vendor_id, q.rfq_id, v.vendor_name, q.quote_number, q.quote_date,
           q.total_amount, q.payment_terms, q.lead_time_days, q.validity_days,
           p.on_time_rate, p.defect_rate, p.deliveries
    FROM quotes q
    JOIN vendors v ON v.id = q.vendor_id
    LEFT JOIN vendor_performance p ON p.vendor_id = q.vendor_id
"""


def weight_params(
    price: Optional[float] = Query(None, ge=0, description=f"Weight for price (default {DEFAULT_WEIGHTS['price']})"),
    lead_time: Optional[float] = Query(None, ge=0, description=f"Weight for lead time (default {DEFAULT_WEIGHTS['lead_time']})"),
    payment_terms: Optional[float] = Query(None, ge=0, description=f"Weight for payment terms (default {DEFAULT_WEIGHTS['payment_terms']})"),
    validity: Optional[float] = Query(None, ge=0, description=f"Weight for quote validity (default {DEFAULT_WEIGHTS['validity']})"),
    reliability: Optional[float] = Query(None, ge=0, description=f"Weight for delivery history (default {DEFAULT_WEIGHTS['reliability']})"),
) -> dict[str, float]:
    """Optional query parameters shared by the ranking endpoints."""
    raw = {"price": price, "lead_time": lead_time, "payment_terms": payment_terms,
           "validity": validity, "reliability": reliability}
    try:
        return normalise_weights({k: v for k, v in raw.items() if v is not None})
    except ValueError as exc:
        raise bad_request(str(exc), field="weights") from exc


def load_quotes(db: Session, rfq_id: Optional[int] = None) -> list[dict[str, Any]]:
    """Quotes with vendor KPIs, optionally only those answering one RFQ."""
    if rfq_id is None:
        return [dict(r) for r in db.execute(text(QUOTES_SQL)).mappings().all()]
    rows = db.execute(text(QUOTES_SQL + " WHERE q.rfq_id = :rfq_id"), {"rfq_id": rfq_id})
    return [dict(r) for r in rows.mappings().all()]


# ---------- saved weight profiles (Sprint 6) ----------

class ProfileIn(BaseModel):
    """A named set of weights, in percent. They do not have to add up to 100."""
    name: str = Field(..., min_length=2, max_length=60)
    description: Optional[str] = Field(None, max_length=200)
    price_weight: float = Field(45, ge=0, le=100)
    lead_time_weight: float = Field(25, ge=0, le=100)
    payment_terms_weight: float = Field(20, ge=0, le=100)
    validity_weight: float = Field(10, ge=0, le=100)
    reliability_weight: float = Field(20, ge=0, le=100)


PROFILE_COLUMNS = ("id, name, description, price_weight, lead_time_weight, payment_terms_weight, "
                   "validity_weight, reliability_weight")


@router.get("/profiles")
def list_profiles(db: Session = Depends(get_tenant_db)):
    """Saved weight presets, e.g. 'Cost saver' or 'Urgent delivery'."""
    rows = db.execute(text(f"SELECT {PROFILE_COLUMNS} FROM ranking_profiles ORDER BY id")).mappings().all()
    return [{k: (float(v) if k.endswith("_weight") else v) for k, v in r.items()} for r in rows]


@router.post("/profiles", status_code=201, dependencies=[Depends(require_feature("custom_profiles"))])
def create_profile(profile: ProfileIn, db: Session = Depends(get_tenant_db)):
    """Save the current slider positions as a named preset."""
    weights = [profile.price_weight, profile.lead_time_weight, profile.payment_terms_weight,
               profile.validity_weight, profile.reliability_weight]
    if sum(weights) == 0:
        raise bad_request("At least one weight must be greater than zero", field="weights")
    exists = db.execute(text("SELECT 1 FROM ranking_profiles WHERE LOWER(name) = LOWER(:n)"),
                        {"n": profile.name.strip()}).first()
    if exists:
        raise conflict(f"A profile named '{profile.name}' already exists")
    row = db.execute(
        text(f"""INSERT INTO ranking_profiles (name, description, price_weight, lead_time_weight,
                                                payment_terms_weight, validity_weight, reliability_weight)
                 VALUES (:name, :description, :price_weight, :lead_time_weight,
                         :payment_terms_weight, :validity_weight, :reliability_weight)
                 RETURNING {PROFILE_COLUMNS}"""),
        {**profile.model_dump(), "name": profile.name.strip()},
    ).mappings().first()
    db.commit()
    return {k: (float(v) if k.endswith("_weight") else v) for k, v in row.items()}


@router.delete("/profiles/{profile_id}")
def delete_profile(profile_id: int, db: Session = Depends(get_tenant_db)):
    row = db.execute(text("DELETE FROM ranking_profiles WHERE id = :id RETURNING id"), {"id": profile_id}).first()
    if row is None:
        raise not_found("Ranking profile", profile_id)
    db.commit()
    return {"deleted": True, "id": profile_id}


@router.get("/weights")
def get_default_weights():
    """The default weight of each criterion (they always sum to 1)."""
    return DEFAULT_WEIGHTS


@router.get("/quotes")
def get_ranked_quotes(weights: dict = Depends(weight_params), db: Session = Depends(get_tenant_db)):
    """Every quotation scored 0-100 per criterion and ranked best first."""
    ranked = rank_quotes(load_quotes(db), weights)
    return {"weights": weights, "results": [r.as_dict() for r in ranked]}


@router.get("/vendors")
def get_ranked_vendors(weights: dict = Depends(weight_params), db: Session = Depends(get_tenant_db)):
    """One row per vendor (its best quote), ranked best first. Row 1 is the recommendation."""
    rows = rank_vendors(load_quotes(db), weights)
    return {
        "weights": weights,
        "recommended": rows[0] if rows else None,
        "results": rows,
    }
