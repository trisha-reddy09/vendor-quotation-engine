"""Turn messy vendor-supplied values into clean database values.

Every function:
- accepts whatever the vendor sent
- returns a clean value, or None when unusable
- never raises on ordinary messy input
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional


# -------------------------
# Amount
# -------------------------

CURRENCY_NOISE = re.compile(
    r"(rs\.?|inr|₹|/-|,|\s)",
    re.IGNORECASE
)


def normalize_amount(value) -> Optional[Decimal]:
    if value is None:
        return None

    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))

    cleaned = CURRENCY_NOISE.sub("", str(value))

    if not cleaned:
        return None

    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        return None

    return amount if amount > 0 else None


# -------------------------
# Days
# -------------------------

WORD_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def normalize_days(value) -> Optional[int]:
    if value is None:
        return None

    if isinstance(value, int):
        return value if value >= 0 else None

    text_value = str(value).strip().lower()

    if not text_value:
        return None

    match = re.search(r"(\d+(?:\.\d+)?)", text_value)

    if match:
        quantity = float(match.group(1))
    else:
        word = next(
            (w for w in WORD_NUMBERS if w in text_value),
            None
        )

        if word is None:
            return None

        quantity = WORD_NUMBERS[word]

    if "month" in text_value:
        multiplier = 30
    elif "week" in text_value:
        multiplier = 7
    else:
        multiplier = 1

    return int(round(quantity * multiplier))


# -------------------------
# Payment Terms
# -------------------------

NET_PATTERN = r"net\s*[-–]?\s*(\d+)"

# Paying in advance ties up our cash before the goods arrive, so for ranking
# it is treated as negative credit (as if we gave the vendor 30 days' credit).
ADVANCE_CREDIT_DAYS = -30


def normalize_payment_terms(value) -> Optional[str]:
    if value is None:
        return None

    text_value = " ".join(str(value).split())

    if not text_value:
        return None

    lowered = text_value.lower()

    # "Net 30", "NET30", "Net-30", "net – 30 days"
    net_match = re.search(NET_PATTERN, lowered)

    if net_match:
        return f"NET {net_match.group(1)}"

    # "30 days credit", "45 days from invoice", "within 45 days of invoice"
    credit_match = re.search(
        r"(\d+)\s*days?\s*(?:credit|(?:of|from|after)\s+(?:the\s+)?(?:date\s+of\s+)?invoice)",
        lowered,
    )

    if credit_match:
        return f"NET {credit_match.group(1)}"

    if "advance" in lowered:
        return text_value.upper()

    if lowered in {
        "immediate",
        "immediately",
        "on delivery",
        "cod",
    }:
        return "IMMEDIATE"

    return text_value


def payment_terms_to_days(value) -> Optional[int]:
    cleaned = normalize_payment_terms(value)

    if cleaned is None:
        return None

    if cleaned == "IMMEDIATE":
        return 0

    match = re.search(NET_PATTERN, cleaned, re.IGNORECASE)

    return int(match.group(1)) if match else None


def credit_days(value) -> Optional[int]:
    """Days of credit the vendor gives us: NET 45 -> 45, IMMEDIATE -> 0,
    ADVANCE -> ADVANCE_CREDIT_DAYS. None when the terms are not understood."""
    cleaned = normalize_payment_terms(value)

    if cleaned is None:
        return None

    if "ADVANCE" in cleaned.upper():
        return ADVANCE_CREDIT_DAYS

    return payment_terms_to_days(cleaned)


# -------------------------
# Date
# -------------------------

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
    "%B %d, %Y",
    "%d %B %Y",
    "%b %d, %Y",
]


def normalize_date(value) -> Optional[date]:
    if value is None:
        return None

    if isinstance(value, date):
        return value

    text_value = str(value).strip()

    if not text_value:
        return None

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text_value, fmt).date()
        except ValueError:
            continue

    return None


# -------------------------
# Quote Number
# -------------------------

def normalize_quote_number(value) -> Optional[str]:
    if value is None:
        return None

    cleaned = " ".join(str(value).split()).upper()

    cleaned = cleaned.replace("/", "-").replace("_", "-")

    cleaned = re.sub(r"-{2,}", "-", cleaned)

    return cleaned or None