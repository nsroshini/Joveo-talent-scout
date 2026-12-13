"""Settings and constants. Everything tunable lives here so the thresholds are easy to find and justify."""

import os

from dotenv import load_dotenv

load_dotenv()


def _streamlit_secrets() -> dict:
    """Flattened Streamlit secrets (top level and one section deep), or {} outside Streamlit."""
    try:
        import streamlit as st

        flat = {}
        for key, value in st.secrets.items():
            if hasattr(value, "items"):          # a [section] table
                flat.update({k: v for k, v in value.items() if not hasattr(v, "items")})
            else:
                flat[key] = value
        return flat
    except Exception:                            # no secrets file, or not running under Streamlit
        return {}


_SECRETS = _streamlit_secrets()


def setting(name: str, default: str = "") -> str:
    """Read a setting from the environment / .env first, then from Streamlit secrets (deployed app)."""
    value = os.getenv(name) or _SECRETS.get(name) or _SECRETS.get(name.lower()) or default
    return str(value).strip().strip('"').strip("'")


ADZUNA_APP_ID = setting("ADZUNA_APP_ID")
ADZUNA_APP_KEY = setting("ADZUNA_APP_KEY")
GOOGLE_API_KEY = setting("GOOGLE_API_KEY") or setting("GEMINI_API_KEY")

GEMINI_MODEL = setting("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_FALLBACK_MODEL = setting("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
# High-volume calls (batch analysis, tool-calling fetch). Its fallback is the main model.
GEMINI_BULK_MODEL = setting("GEMINI_BULK_MODEL", GEMINI_FALLBACK_MODEL)

# Countries Adzuna covers, and the currency its salaries come back in.
COUNTRY_CURRENCY = {
    "gb": "GBP", "us": "USD", "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL",
    "ca": "CAD", "ch": "CHF", "de": "EUR", "es": "EUR", "fr": "EUR", "in": "INR",
    "it": "EUR", "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD",
    "za": "ZAR",
}
# Currencies pay can be shown in (every currency Adzuna reports in), for the UI dropdown.
CURRENCIES = sorted(set(COUNTRY_CURRENCY.values()))

# --- Protecting the Adzuna quota on the public app ---------------------------
# Live (uncached) Adzuna calls allowed per day across the whole app; cached repeats are free.
ADZUNA_DAILY_CALL_CAP = int(setting("ADZUNA_DAILY_CALL_CAP", "40"))
# Searches one browser session may start; an access code (if set) lifts the limit.
SEARCHES_PER_SESSION = int(setting("SEARCHES_PER_SESSION", "3"))
APP_ACCESS_CODE = setting("APP_ACCESS_CODE")

# --- Graph limits -----------------------------------------------------------
MAX_CLARIFY_ROUNDS = 2       # after this many rounds we proceed on stated assumptions
MAX_FETCH_RETRIES = 2        # "broaden and fetch again, at most twice" (spec)
MIN_RELEVANT_POSTINGS = 30   # below this, medians and skill shares are too unstable to trust
MAX_TOOL_CALLS_PER_ATTEMPT = 6
MAX_PAGES_PER_CALL = int(setting("ADZUNA_MAX_PAGES", "5"))  # 50 results per page; set 1 on a trial key
MAX_POSTINGS_TO_ANALYSE = 400
BATCH_SIZE = 40              # postings per LLM analysis call (keeps structured output reliable)
MAX_PARALLEL_LLM_CALLS = int(setting("MAX_PARALLEL_LLM_CALLS", "3"))  # free-tier rate limits

# --- Confidence thresholds (number of postings behind a finding) -------------
# High   : >= 30 postings  -> a median / share computed from 30+ points is stable to a few %
# Medium : 10-29 postings  -> directionally right, but one employer can still skew it
# Low    : < 10 postings   -> anecdotal; directional only
CONF_HIGH_N = 30
CONF_MEDIUM_N = 10
# Salary needs consistency too: middle-50% spread wider than this share of the median
# means the postings describe different jobs/levels, so we downgrade one level.
SALARY_SPREAD_DOWNGRADE = 0.8
