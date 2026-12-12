"""Model factory. Primary Gemini model with a lighter Gemini model as fallback.

`structured(schema)` returns a runnable that must produce `schema`; if the primary model
errors or returns output that fails Pydantic validation, LangChain's `with_fallbacks`
re-runs the same prompt on the fallback model.
"""

from __future__ import annotations

from functools import lru_cache

from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI

from . import config


@lru_cache(maxsize=4)
def chat(model: str | None = None) -> ChatGoogleGenerativeAI:
    if not config.GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY is not set: add it to .env (local) or to the app's Secrets (Streamlit Cloud: Manage app > Settings > Secrets)")
    return ChatGoogleGenerativeAI(
        model=model or config.GEMINI_MODEL,
        google_api_key=config.GOOGLE_API_KEY,
        temperature=0,
        max_retries=3,      # retries 429 / transient errors with backoff
        timeout=90,
    )


def structured(schema) -> Runnable:
    primary = chat(config.GEMINI_MODEL).with_structured_output(schema)
    fallback = chat(config.GEMINI_FALLBACK_MODEL).with_structured_output(schema)
    return primary.with_fallbacks([fallback])


def with_tools(tools: list) -> Runnable:
    primary = chat(config.GEMINI_MODEL).bind_tools(tools)
    fallback = chat(config.GEMINI_FALLBACK_MODEL).bind_tools(tools)
    return primary.with_fallbacks([fallback])
