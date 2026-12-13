"""Thin Adzuna Jobs API client with retries for rate limits, timeouts and 5xx errors."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from . import config

BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"


class AdzunaError(Exception):
    pass


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (requests.Timeout, requests.ConnectionError)):
        return True
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return False


@retry(
    retry=retry_if_exception(_is_retryable),
    wait=wait_exponential(multiplier=1, min=2, max=20),
    stop=stop_after_attempt(4),
    reraise=True,
)
def _get(url: str, params: dict) -> dict:
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json()


def search_page(
    what: str,
    where: str,
    country: str,
    page: int = 1,
    max_days_old: int = 30,
    distance_km: int | None = None,
    results_per_page: int = 50,
) -> dict:
    if not (config.ADZUNA_APP_ID and config.ADZUNA_APP_KEY):
        raise AdzunaError("ADZUNA_APP_ID / ADZUNA_APP_KEY are not set: add them to .env (local) or to the app's Secrets (Streamlit Cloud)")
    country = country.lower().strip()
    if country not in config.COUNTRY_CURRENCY:
        raise AdzunaError(
            f"Country '{country}' is not covered by Adzuna. Supported: {', '.join(sorted(config.COUNTRY_CURRENCY))}"
        )
    params = {
        "app_id": config.ADZUNA_APP_ID,
        "app_key": config.ADZUNA_APP_KEY,
        "results_per_page": results_per_page,
        "what": what,
        "max_days_old": max_days_old,
        "content-type": "application/json",
    }
    if where:
        params["where"] = where
    if distance_km:
        params["distance"] = distance_km
    url = BASE_URL.format(country=country, page=page)
    cached = _cache_read(url, params)
    if cached is not None:
        return cached
    if calls_today() >= config.ADZUNA_DAILY_CALL_CAP:
        raise AdzunaError(f"The app's daily limit of {config.ADZUNA_DAILY_CALL_CAP} live Adzuna calls is used up "
                          f"(it protects the free quota). Searches made in the last 24 hours still work from cache.")
    try:
        data = _get(url, params)
        _record_call()
        _cache_write(url, params, data)
        return data
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        raise AdzunaError(f"Adzuna HTTP {code} for '{what}' in '{where or country}'") from e
    except (requests.Timeout, requests.ConnectionError) as e:
        raise AdzunaError(f"Adzuna unreachable after retries: {type(e).__name__}") from e


# ---------------------------------------------------------------- response cache
# The free/trial Adzuna tier has a small call quota, so identical searches are served from
# disk for CACHE_HOURS. Keys are hashed without credentials. Set ADZUNA_CACHE_HOURS=0 to disable.
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "adzuna_cache"
CACHE_HOURS = float(config.setting("ADZUNA_CACHE_HOURS", "24"))


def _cache_path(url: str, params: dict) -> Path:
    safe = {k: v for k, v in params.items() if k not in ("app_id", "app_key")}
    key = hashlib.sha256(json.dumps([url, safe], sort_keys=True).encode()).hexdigest()[:24]
    return CACHE_DIR / f"{key}.json"


def _cache_read(url: str, params: dict) -> dict | None:
    if CACHE_HOURS <= 0:
        return None
    path = _cache_path(url, params)
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_HOURS * 3600:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return None


def _cache_write(url: str, params: dict, data: dict) -> None:
    if CACHE_HOURS <= 0:
        return
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _cache_path(url, params).write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # caching is best-effort


def normalise(raw: dict, country: str, query: str) -> dict:
    """Keep only the fields we use, with stable types."""
    predicted = str(raw.get("salary_is_predicted", "0")) == "1"
    return {
        "id": str(raw.get("id", "")),
        "title": (raw.get("title") or "").strip(),
        "company": ((raw.get("company") or {}).get("display_name") or "Unknown").strip(),
        "location": ((raw.get("location") or {}).get("display_name") or "").strip(),
        "created": raw.get("created"),
        "salary_min": raw.get("salary_min"),
        "salary_max": raw.get("salary_max"),
        "salary_is_predicted": predicted,
        "contract_time": raw.get("contract_time"),
        "category": (raw.get("category") or {}).get("label"),
        "description": (raw.get("description") or "").strip(),
        "url": raw.get("redirect_url"),
        "country": country,
        "query": query,
    }


# ---------------------------------------------------------------- usage counter
USAGE_FILE = CACHE_DIR.parent / "adzuna_usage.json"


def usage() -> dict:
    """{"total": live calls ever recorded on this machine, "days": {"YYYY-MM-DD": calls}}."""
    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"total": 0, "days": {}}


def calls_today() -> int:
    return usage()["days"].get(time.strftime("%Y-%m-%d"), 0)


def _record_call() -> None:
    try:
        u = usage()
        day = time.strftime("%Y-%m-%d")
        u["total"] = u.get("total", 0) + 1
        u["days"][day] = u["days"].get(day, 0) + 1
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        USAGE_FILE.write_text(json.dumps(u), encoding="utf-8")
    except OSError:
        pass
