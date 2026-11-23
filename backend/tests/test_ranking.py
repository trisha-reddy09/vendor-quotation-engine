"""Unit tests for the ranking engine (no database needed)."""
import pytest

from app.services.ranking import (
    criterion_score, effective_cost, normalise_weights, rank_quotes, rank_vendors, reliability_index,
)


def q(id, vendor_id, amount, lead, terms, validity=30):
    return {"id": id, "vendor_id": vendor_id, "vendor_name": f"V{vendor_id}", "quote_number": f"Q-{id}",
            "total_amount": amount, "lead_time_days": lead, "payment_terms": terms, "validity_days": validity}


def test_weights_are_rescaled_to_one():
    w = normalise_weights({"price": 2, "lead_time": 1, "payment_terms": 1, "validity": 0, "reliability": 0})
    assert w == {"price": 0.5, "lead_time": 0.25, "payment_terms": 0.25, "validity": 0.0, "reliability": 0.0}


@pytest.mark.parametrize("bad", [{"price": -1}, {"colour": 1},
                                 {"price": 0, "lead_time": 0, "payment_terms": 0, "validity": 0, "reliability": 0}])
def test_invalid_weights_rejected(bad):
    with pytest.raises(ValueError):
        normalise_weights(bad)


def test_criterion_score_min_max():
    assert criterion_score(50, 50, 150, higher_is_better=False) == 100   # cheapest
    assert criterion_score(150, 50, 150, higher_is_better=False) == 0    # most expensive
    assert criterion_score(100, 50, 150, higher_is_better=False) == 50
    assert criterion_score(45, 0, 45, higher_is_better=True) == 100      # longest credit
    assert criterion_score(7, 7, 7, higher_is_better=False) == 100       # all equal
    assert criterion_score(None, 0, 10, higher_is_better=True) == 0      # missing


def test_cheapest_wins_when_only_price_matters():
    quotes = [q(1, 1, 120000, 5, "Net-45"), q(2, 2, 90000, 30, "Advance")]
    ranked = rank_quotes(quotes, {"price": 1, "lead_time": 0, "payment_terms": 0, "validity": 0, "reliability": 0})
    assert [r.quote["id"] for r in ranked] == [2, 1]


def test_fast_net45_quote_beats_cheapest_advance_quote():
    quotes = [
        q(1, 1, 100000, 7, "Net-45", 45),   # slightly dearer but fast, with credit
        q(2, 2, 95000, 30, "Advance", 15),  # cheapest but slow and paid upfront
        q(3, 3, 130000, 10, "Net-30", 30),
    ]
    ranked = rank_quotes(quotes)
    assert ranked[0].quote["id"] == 1
    assert ranked[0].rank == 1 and ranked[-1].rank == 3
    assert all(0 <= r.total_score <= 100 for r in ranked)


def test_payment_terms_text_is_understood():
    ranked = rank_quotes([q(1, 1, 100, 5, "Net-30"), q(2, 1, 100, 5, "NET 45 days"), q(3, 1, 100, 5, "100% advance")])
    credit = {r.quote["id"]: r.quote["credit_days"] for r in ranked}
    assert credit == {1: 30, 2: 45, 3: -30}


def test_missing_values_score_zero_and_warn():
    ranked = rank_quotes([q(1, 1, 100, None, "Net-30"), q(2, 2, 100, 5, "Net-30")])
    by_id = {r.quote["id"]: r for r in ranked}
    assert by_id[1].scores["lead_time"] == 0
    assert any("lead time" in w for w in by_id[1].warnings)
    assert by_id[2].warnings == ["no delivery history - neutral reliability score"]


def test_effective_cost_rewards_credit():
    assert effective_cost(100000, 0) == 100000
    assert effective_cost(100000, 365) == pytest.approx(88000)
    assert effective_cost(None, 30) is None


def test_rank_vendors_keeps_best_quote_per_vendor():
    quotes = [q(1, 1, 100, 5, "Net-30"), q(2, 1, 200, 20, "Advance"), q(3, 2, 150, 10, "Net-30")]
    rows = rank_vendors(quotes)
    assert [r["vendor_id"] for r in rows] == [1, 2]
    assert rows[0]["id"] == 1 and rows[0]["quote_count"] == 2 and rows[0]["vendor_rank"] == 1


def test_empty_input():
    assert rank_quotes([]) == []
    assert rank_vendors([]) == []


def test_reliability_index():
    assert reliability_index(1.0, 0.0) == 100
    assert reliability_index(0.5, 0.025) == pytest.approx(100 * (0.6 * 0.5 + 0.4 * 0.5))
    assert reliability_index(1.0, 0.20) == pytest.approx(60)   # defects above the 5% ceiling earn nothing
    assert reliability_index(None, None) is None


def test_reliable_vendor_overtakes_cheaper_unreliable_one():
    cheap_late = {**q(1, 1, 95000, 10, "Net-30"), "on_time_rate": 0.25, "defect_rate": 0.04}
    dear_reliable = {**q(2, 2, 100000, 10, "Net-30"), "on_time_rate": 1.0, "defect_rate": 0.0}
    assert rank_quotes([cheap_late, dear_reliable], {"price": 0}) [0].quote["id"] == 2  # only non-price criteria
    # A quality-first buyer: reliability counts more than a 5% price difference.
    ranked = rank_quotes([cheap_late, dear_reliable], {"price": 30, "reliability": 50, "lead_time": 0,
                                                       "payment_terms": 0, "validity": 0})
    assert ranked[0].quote["id"] == 2


def test_vendor_without_history_gets_neutral_reliability():
    ranked = rank_quotes([q(1, 1, 100, 5, "Net-30"), {**q(2, 2, 100, 5, "Net-30"), "on_time_rate": 1, "defect_rate": 0}])
    new = next(r for r in ranked if r.quote["id"] == 1)
    assert new.scores["reliability"] == 50
    assert any("no delivery history" in w for w in new.warnings)
