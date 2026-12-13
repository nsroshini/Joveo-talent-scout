"""Exchange rates for showing pay in a currency other than the one postings use.

Rates are the European Central Bank reference rates, served free and without a key by the
Frankfurter API. They are cached on disk for 24 hours (the ECB publishes once per working day).
If the API cannot be reached, the last cached rates are used, and failing that a built-in
snapshot. The brief always states which rate, date and source were used.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import requests

URL = "https://api.frankfurter.dev/v1/latest?base=EUR"
CACHE_FILE = Path(__file__).resolve().parent.parent / "data" / "fx_cache.json"
CACHE_SECONDS = 24 * 3600

CURRENCY_NAMES = {
    "USD": "US dollar", "EUR": "Euro", "GBP": "British pound", "INR": "Indian rupee",
    "AUD": "Australian dollar", "CAD": "Canadian dollar", "NZD": "New Zealand dollar",
    "SGD": "Singapore dollar", "CHF": "Swiss franc", "BRL": "Brazilian real",
    "MXN": "Mexican peso", "PLN": "Polish zloty", "ZAR": "South African rand",
}

# ECB reference rates (EUR base) from 2026-12-11, used only when no live or cached rate exists.
_SNAPSHOT = {
    "date": "2026-12-11",
    "rates": {"EUR": 1.0, "USD": 1.082, "GBP": 0.83505, "INR": 100.004, "AUD": 1.6561, "CAD": 1.5524,
              "NZD": 2.0065, "SGD": 1.4024, "CHF": 0.9297, "BRL": 6.2078, "MXN": 21.5423,
              "PLN": 4.4675, "ZAR": 18.9058},
}


class FxError(Exception):
    pass


def _fetch() -> dict:
    resp = requests.get(URL, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    rates = {k.upper(): float(v) for k, v in data["rates"].items()}
    rates["EUR"] = 1.0
    return {"date": data["date"], "rates": rates, "fetched_at": time.time()}


def rates() -> tuple[dict, str, str]:
    """Return (EUR-based rates, rate date, source description)."""
    cached = None
    if CACHE_FILE.exists():
        try:
            cached = json.loads(CACHE_FILE.read_text())
        except (OSError, ValueError):
            cached = None
    if cached and time.time() - cached.get("fetched_at", 0) < CACHE_SECONDS:
        return cached["rates"], cached["date"], "ECB reference rate via Frankfurter"
    try:
        fresh = _fetch()
        CACHE_FILE.parent.mkdir(exist_ok=True)
        CACHE_FILE.write_text(json.dumps(fresh))
        return fresh["rates"], fresh["date"], "ECB reference rate via Frankfurter"
    except Exception:
        if cached:
            return cached["rates"], cached["date"], "ECB reference rate (cached; live rates unavailable)"
        return _SNAPSHOT["rates"], _SNAPSHOT["date"], "ECB reference rate (built-in snapshot; live rates unavailable)"


def conversion(source: str, target: str) -> dict:
    """How many `target` units one `source` unit buys, with the date and source of the rate."""
    table, date, origin = rates()
    source, target = source.upper(), target.upper()
    if source not in table or target not in table:
        raise FxError(f"No exchange rate for {source} to {target}.")
    return {"source": source, "target": target, "rate": table[target] / table[source], "date": date, "origin": origin}


def fmt_rate(rate: float) -> str:
    """Enough significant digits to be useful for both 0.0108 and 92.4."""
    return f"{rate:.4g}" if rate < 1 else f"{rate:,.2f}"
