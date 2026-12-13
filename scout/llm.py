"""Model factory. Primary Gemini model with a lighter Gemini model as fallback.

`structured(schema)` returns a runnable that must produce `schema`; if the primary model
errors or returns output that fails Pydantic validation, LangChain's `with_fallbacks`
re-runs the same prompt on the fallback model.

Free-tier quotas are per model and per day, and the main model's is small (20 requests a day
for gemini-3.5-flash). So the high-volume calls (batch analysis, one per 40 postings, and the
tool-calling fetch) go to the bulk model, and the main model is kept for the calls where quality
shows most: the clarity check, the search plan and the brief.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI

from . import config


BULK_SCHEMAS = {"BatchAnalysis"}


@lru_cache(maxsize=8)
def chat(model: str | None = None, max_retries: int = 3) -> ChatGoogleGenerativeAI:
    if not config.GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY is not set: add it to .env (local) or to the app's Secrets (Streamlit Cloud: Manage app > Settings > Secrets)")
    return ChatGoogleGenerativeAI(
        model=model or config.GEMINI_MODEL,
        google_api_key=config.GOOGLE_API_KEY,
        temperature=0,
        max_retries=max_retries,   # retries 429 / transient errors with backoff
        timeout=90,
    )


def _pair(bulk: bool) -> tuple[ChatGoogleGenerativeAI, ChatGoogleGenerativeAI]:
    """Bulk calls run in parallel and mostly hit the per-minute limit, which clears in seconds, so
    the bulk model retries with backoff; the main model hands over at once (its daily quota is the
    likely cause)."""
    first = config.GEMINI_BULK_MODEL if bulk else config.GEMINI_MODEL
    second = config.GEMINI_MODEL if first == config.GEMINI_FALLBACK_MODEL else config.GEMINI_FALLBACK_MODEL
    return chat(first, 4 if bulk else 1), chat(second, 3)


def structured(schema) -> Runnable:
    primary, fallback = _pair(schema.__name__ in BULK_SCHEMAS)
    return primary.with_structured_output(schema).with_fallbacks([fallback.with_structured_output(schema)])


def with_tools(tools: list) -> Runnable:
    primary, fallback = _pair(bulk=True)
    return primary.bind_tools(tools).with_fallbacks([fallback.bind_tools(tools)])
