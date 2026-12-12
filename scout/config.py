"""Settings and constants. Everything tunable lives here so the thresholds are easy to find and justify."""

import os

from dotenv import load_dotenv

load_dotenv()

ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

# Countries Adzuna covers, and the currency its salaries come back in.
COUNTRY_CURRENCY = {
    "gb": "GBP", "us": "USD", "at": "EUR", "au": "AUD", "be": "EUR", "br": "BRL",
    "ca": "CAD", "ch": "CHF", "de": "EUR", "es": "EUR", "fr": "EUR", "in": "INR",
    "it": "EUR", "mx": "MXN", "nl": "EUR", "nz": "NZD", "pl": "PLN", "sg": "SGD",
    "za": "ZAR",
}

# --- Graph limits -----------------------------------------------------------
MAX_CLARIFY_ROUNDS = 2       # after this many rounds we proceed on stated assumptions
MAX_FETCH_RETRIES = 2        # "broaden and fetch again, at most twice" (spec)
MIN_RELEVANT_POSTINGS = 30   # below this, medians and skill shares are too unstable to trust
MAX_TOOL_CALLS_PER_ATTEMPT = 6
MAX_PAGES_PER_CALL = int(os.getenv("ADZUNA_MAX_PAGES", "5"))  # 50 results per page; set 1 on a trial key
MAX_POSTINGS_TO_ANALYSE = 400
BATCH_SIZE = 40              # postings per LLM analysis call (keeps structured output reliable)
MAX_PARALLEL_LLM_CALLS = int(os.getenv("MAX_PARALLEL_LLM_CALLS", "3"))  # free-tier rate limits

# --- Confidence thresholds (number of postings behind a finding) -------------
# High   : >= 30 postings  -> a median / share computed from 30+ points is stable to a few %
# Medium : 10-29 postings  -> directionally right, but one employer can still skew it
# Low    : < 10 postings   -> anecdotal; directional only
CONF_HIGH_N = 30
CONF_MEDIUM_N = 10
# Salary needs consistency too: middle-50% spread wider than this share of the median
# means the postings describe different jobs/levels, so we downgrade one level.
SALARY_SPREAD_DOWNGRADE = 0.8
