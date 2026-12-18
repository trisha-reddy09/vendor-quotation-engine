"""Unit tests for RFQ value normalisation."""
import pytest

from app.services.normalizer import (
    credit_days, normalize_amount, normalize_days, normalize_payment_terms,
)


@pytest.mark.parametrize("raw, clean, days", [
    ("Net-30", "NET 30", 30),       # regression: the dashed form was not recognised before Sprint 5
    ("Net 45 days", "NET 45", 45),
    ("NET30", "NET 30", 30),
    ("30 days credit", "NET 30", 30),
    ("Payment within 45 days of invoice", "NET 45", 45),
    ("Net 30 days from date of invoice", "NET 30", 30),
    ("COD", "IMMEDIATE", 0),
    ("Advance", "ADVANCE", -30),
    (None, None, None),
])
def test_payment_terms(raw, clean, days):
    assert normalize_payment_terms(raw) == clean
    assert credit_days(raw) == days


@pytest.mark.parametrize("raw, expected", [("Rs. 1,20,000/-", 120000), ("INR 85000", 85000), ("abc", None), ("-5", None)])
def test_amount(raw, expected):
    assert normalize_amount(raw) == expected


@pytest.mark.parametrize("raw, expected", [("2 weeks", 14), ("1 month", 30), ("ten days", 10), ("", None)])
def test_days(raw, expected):
    assert normalize_days(raw) == expected
