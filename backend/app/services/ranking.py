"""Vendor quotation ranking engine.

Every quote is scored 0-100 on each criterion, relative to the other quotes
being compared, and the criterion scores are combined with weights:

    total = sum(weight_i * score_i)            (weights are rescaled to sum to 1)

Criterion scores use min-max normalisation, so the best quote in the set gets
100 and the worst gets 0:

    lower is better  (price, lead time):        score = 100 * (max - x) / (max - min)
    higher is better (credit days, validity):   score = 100 * (x - min) / (max - min)

If every quote has the same value the criterion cannot tell them apart and
everyone gets 100. A missing value scores 0 and produces a warning, so a vendor
cannot win by leaving fields blank.

Reliability (Sprint 7) comes from the vendor's delivery history:

    reliability index = 100 * (0.6 * on-time rate + 0.4 * quality)
    quality           = max(0, 1 - defect rate / 5%)       (5% defects or more -> 0)

The reliability index is already an absolute 0-100 measure, so it is used
as-is instead of being min-max scaled: a vendor that is late half the time
should not score 100 just because everyone else is even worse.
A vendor with no completed deliveries gets a neutral 50 for this criterion
(with a warning) so new suppliers are neither rewarded nor punished.

Payment terms are converted to "credit days" first (NET 45 -> 45,
immediate -> 0, advance -> -30) because a longer credit period lets us sell the
hardware before paying for it.

This module is pure Python with no database access, so it is easy to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Iterable, Optional

from app.services.normalizer import credit_days

# Default importance of each criterion. Procurement can override these per request.
DEFAULT_WEIGHTS: dict[str, float] = {
    "price": 0.40,
    "lead_time": 0.20,
    "payment_terms": 0.15,
    "validity": 0.05,
    "reliability": 0.20,
}

# Criterion -> (field read from the quote, True if a higher value is better)
CRITERIA: dict[str, tuple[str, bool]] = {
    "price": ("total_amount", False),
    "lead_time": ("lead_time_days", False),
    "payment_terms": ("credit_days", True),
    "validity": ("validity_days", True),
    "reliability": ("reliability_index", True),
}

# Score given when a value is missing. Unknown history is neutral; a missing
# price or lead time is penalised so blank fields cannot win.
MISSING_SCORE: dict[str, float] = {"reliability": 50.0}

# Criteria whose values are already on an absolute 0-100 scale.
ABSOLUTE: set[str] = {"reliability"}

ON_TIME_SHARE = 0.6
DEFECT_CEILING = 0.05  # 5% defective units or worse earns no quality points


def reliability_index(on_time_rate: Optional[float], defect_rate: Optional[float]) -> Optional[float]:
    """0-100 index from delivery history; None when the vendor has no history."""
    if on_time_rate is None:
        return None
    quality = max(0.0, 1 - float(defect_rate or 0) / DEFECT_CEILING)
    return 100.0 * (ON_TIME_SHARE * float(on_time_rate) + (1 - ON_TIME_SHARE) * quality)

# Annual cost of money used to show the "effective cost" of a credit period.
ANNUAL_INTEREST_RATE = 0.12


@dataclass
class RankedQuote:
    quote: dict[str, Any]
    scores: dict[str, float]
    total_score: float
    effective_cost: Optional[float]
    warnings: list[str] = field(default_factory=list)
    rank: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            **self.quote,
            "scores": {k: round(v, 2) for k, v in self.scores.items()},
            "total_score": round(self.total_score, 2),
            "effective_cost": None if self.effective_cost is None else round(self.effective_cost, 2),
            "warnings": self.warnings,
        }


def normalise_weights(weights: Optional[dict[str, float]] = None) -> dict[str, float]:
    """Fill in defaults, reject negatives and rescale so the weights sum to 1."""
    merged = dict(DEFAULT_WEIGHTS)
    for key, value in (weights or {}).items():
        if key not in DEFAULT_WEIGHTS:
            raise ValueError(f"Unknown criterion '{key}'")
        if value is None:
            continue
        if value < 0:
            raise ValueError(f"Weight for '{key}' cannot be negative")
        merged[key] = float(value)

    total = sum(merged.values())
    if total == 0:
        raise ValueError("At least one weight must be greater than zero")
    return {key: value / total for key, value in merged.items()}


def criterion_score(value: Optional[float], low: float, high: float, higher_is_better: bool) -> float:
    """Min-max score in the range 0-100 (see module docstring)."""
    if value is None:
        return 0.0
    if high == low:
        return 100.0
    if higher_is_better:
        return 100.0 * (value - low) / (high - low)
    return 100.0 * (high - value) / (high - low)


def effective_cost(amount: Optional[float], credit: Optional[int],
                   annual_rate: float = ANNUAL_INTEREST_RATE) -> Optional[float]:
    """Price adjusted for the value of the credit period.

    Paying Rs. 1,00,000 after 45 days is cheaper than paying it today, because the
    money can earn interest meanwhile: cost * (1 - rate * days / 365).
    """
    if amount is None:
        return None
    return amount * (1 - annual_rate * (credit or 0) / 365)


def _number(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


def rank_quotes(quotes: Iterable[dict[str, Any]],
                weights: Optional[dict[str, float]] = None) -> list[RankedQuote]:
    """Score and rank quotes, best first. Ties are broken by the lower price."""
    quotes = [dict(q) for q in quotes]
    if not quotes:
        return []
    w = normalise_weights(weights)

    # Prepare the comparable numeric values for each quote.
    prepared = []
    for q in quotes:
        values = {
            "total_amount": _number(q.get("total_amount")),
            "lead_time_days": _number(q.get("lead_time_days")),
            "credit_days": _number(credit_days(q.get("payment_terms"))),
            "validity_days": _number(q.get("validity_days")),
            "reliability_index": reliability_index(q.get("on_time_rate"), q.get("defect_rate")),
        }
        prepared.append((q, values))

    # Range of each field across the set (ignoring missing values).
    ranges = {}
    for _, (fname, _) in CRITERIA.items():
        present = [v[fname] for _, v in prepared if v[fname] is not None]
        ranges[fname] = (min(present), max(present)) if present else (0.0, 0.0)

    ranked = []
    for q, values in prepared:
        scores, warnings = {}, []
        for criterion, (fname, higher_better) in CRITERIA.items():
            low, high = ranges[fname]
            if values[fname] is None and criterion in MISSING_SCORE:
                scores[criterion] = MISSING_SCORE[criterion]
                warnings.append(f"no delivery history - neutral {criterion} score")
                continue
            if criterion in ABSOLUTE:
                scores[criterion] = values[fname]
                continue
            scores[criterion] = criterion_score(values[fname], low, high, higher_better)
            if values[fname] is None:
                warnings.append(f"{criterion.replace('_', ' ')} is missing or unreadable - scored 0")
        total = sum(w[c] * s for c, s in scores.items())
        q["credit_days"] = None if values["credit_days"] is None else int(values["credit_days"])
        q["reliability_index"] = None if values["reliability_index"] is None else round(values["reliability_index"], 1)
        ranked.append(RankedQuote(
            quote=q,
            scores=scores,
            total_score=total,
            effective_cost=effective_cost(values["total_amount"], q["credit_days"]),
            warnings=warnings,
        ))

    ranked.sort(key=lambda r: (-r.total_score, _number(r.quote.get("total_amount")) or float("inf")))
    for position, item in enumerate(ranked, start=1):
        item.rank = position
    return ranked


def rank_vendors(quotes: Iterable[dict[str, Any]],
                 weights: Optional[dict[str, float]] = None) -> list[dict[str, Any]]:
    """One row per vendor: its best-scoring quote, plus how many quotes it sent."""
    ranked = rank_quotes(quotes, weights)
    best: dict[Any, dict[str, Any]] = {}
    counts: dict[Any, int] = {}
    for item in ranked:
        vid = item.quote.get("vendor_id")
        counts[vid] = counts.get(vid, 0) + 1
        if vid not in best:  # ranked is best-first, so the first one seen is the best
            best[vid] = item.as_dict()
    rows = sorted(best.values(), key=lambda r: r["rank"])
    for position, row in enumerate(rows, start=1):
        row["best_quote_rank"] = row.pop("rank")
        row["vendor_rank"] = position
        row["quote_count"] = counts[row["vendor_id"]]
    return rows
