"""Ranking endpoints: score every quotation and recommend the best vendor."""

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import bad_request
from app.services.ranking import DEFAULT_WEIGHTS, normalise_weights, rank_quotes, rank_vendors

router = APIRouter(prefix="/rankings", tags=["Rankings"])

QUOTES_SQL = """
    SELECT q.id, q.vendor_id, v.vendor_name, q.quote_number, q.quote_date,
           q.total_amount, q.payment_terms, q.lead_time_days, q.validity_days
    FROM quotes q
    JOIN vendors v ON v.id = q.vendor_id
"""


def weight_params(
    price: Optional[float] = Query(None, ge=0, description=f"Weight for price (default {DEFAULT_WEIGHTS['price']})"),
    lead_time: Optional[float] = Query(None, ge=0, description=f"Weight for lead time (default {DEFAULT_WEIGHTS['lead_time']})"),
    payment_terms: Optional[float] = Query(None, ge=0, description=f"Weight for payment terms (default {DEFAULT_WEIGHTS['payment_terms']})"),
    validity: Optional[float] = Query(None, ge=0, description=f"Weight for quote validity (default {DEFAULT_WEIGHTS['validity']})"),
) -> dict[str, float]:
    """Optional query parameters shared by the ranking endpoints."""
    raw = {"price": price, "lead_time": lead_time, "payment_terms": payment_terms, "validity": validity}
    try:
        return normalise_weights({k: v for k, v in raw.items() if v is not None})
    except ValueError as exc:
        raise bad_request(str(exc), field="weights") from exc


def _load_quotes(db: Session) -> list[dict[str, Any]]:
    return [dict(r) for r in db.execute(text(QUOTES_SQL)).mappings().all()]


@router.get("/weights")
def get_default_weights():
    """The default weight of each criterion (they always sum to 1)."""
    return DEFAULT_WEIGHTS


@router.get("/quotes")
def get_ranked_quotes(weights: dict = Depends(weight_params), db: Session = Depends(get_db)):
    """Every quotation scored 0-100 per criterion and ranked best first."""
    ranked = rank_quotes(_load_quotes(db), weights)
    return {"weights": weights, "results": [r.as_dict() for r in ranked]}


@router.get("/vendors")
def get_ranked_vendors(weights: dict = Depends(weight_params), db: Session = Depends(get_db)):
    """One row per vendor (its best quote), ranked best first. Row 1 is the recommendation."""
    rows = rank_vendors(_load_quotes(db), weights)
    return {
        "weights": weights,
        "recommended": rows[0] if rows else None,
        "results": rows,
    }
