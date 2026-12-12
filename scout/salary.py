"""Salary normalisation: put every disclosed salary on one currency and one period (annual).

Rules, in order:
1. Postings where Adzuna *predicted* the salary are excluded - they are a model estimate,
   not employer-disclosed pay, and would make "share of postings that disclose pay" a lie.
2. Midpoint of min/max (or whichever exists) is the posting's value.
3. Period comes from text cues in the title/description ("per hour", "per month", "LPA" ...).
4. With no cue, period is inferred from magnitude using per-currency thresholds.
   Each inference is counted so the brief can state the assumption.
"""

from __future__ import annotations

import re
import statistics
from typing import Optional

# (hourly if value below, monthly if value below) - otherwise annual.
# Hand-set per currency because purchasing power differs: INR 90,000 is a monthly
# salary, USD 90,000 is annual.
PERIOD_THRESHOLDS = {
    "USD": (200, 15_000), "GBP": (150, 12_000), "EUR": (150, 12_000), "CHF": (200, 15_000),
    "AUD": (250, 15_000), "CAD": (250, 15_000), "NZD": (250, 15_000), "SGD": (250, 20_000),
    "INR": (2_000, 100_000), "BRL": (500, 40_000), "MXN": (1_000, 150_000),
    "PLN": (500, 40_000), "ZAR": (1_000, 150_000),
}
ANNUALISE = {"hourly": 2080, "daily": 260, "monthly": 12, "annual": 1}

_CUES = [
    ("hourly", re.compile(r"(per|an|/)\s?(hour|hr)\b|hourly", re.I)),
    ("daily", re.compile(r"(per|a|/)\s?day\b|daily rate", re.I)),
    ("monthly", re.compile(r"(per|a|/)\s?month\b|monthly|\bp\.?m\.?\b", re.I)),
    ("annual", re.compile(r"(per|a|/)\s?(year|annum)\b|annual|\bp\.?a\.?\b|\blpa\b|\bctc\b", re.I)),
]


def detect_period(text: str, value: float, currency: str) -> tuple[str, str]:
    """Return (period, basis) where basis is 'text' or 'magnitude'."""
    for period, pattern in _CUES:
        if pattern.search(text or ""):
            return period, "text"
    hourly_below, monthly_below = PERIOD_THRESHOLDS.get(currency, (200, 15_000))
    if value < hourly_below:
        return "hourly", "magnitude"
    if value < monthly_below:
        return "monthly", "magnitude"
    return "annual", "magnitude"


def annual_salary(posting: dict, currency: str) -> Optional[dict]:
    """Annualised salary for one posting, or None if it does not disclose pay."""
    if posting.get("salary_is_predicted"):
        return None
    lo, hi = posting.get("salary_min"), posting.get("salary_max")
    vals = [float(v) for v in (lo, hi) if isinstance(v, (int, float)) and v > 0]
    if not vals:
        return None
    mid = sum(vals) / len(vals)
    period, basis = detect_period(f"{posting.get('title', '')} {posting.get('description', '')}", mid, currency)
    return {"annual": mid * ANNUALISE[period], "period_found": period, "basis": basis}


def summarise(values: list[float]) -> dict:
    """Median and middle 50% (P25-P75)."""
    if not values:
        return {"median": None, "p25": None, "p75": None}
    if len(values) == 1:
        v = values[0]
        return {"median": v, "p25": v, "p75": v}
    q = statistics.quantiles(values, n=4, method="inclusive")
    return {"median": statistics.median(values), "p25": q[0], "p75": q[2]}
