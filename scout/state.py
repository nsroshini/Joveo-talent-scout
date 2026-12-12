"""Typed graph state.

Values are kept as plain dicts/lists (Pydantic models are dumped before they go in) so the
checkpointer can serialise every field without custom types.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ScoutState(TypedDict, total=False):
    # ---- input (Step 1) ----
    request: dict                 # raw hiring request: role, location, seniority, work_mode, currency, user_id
    review_plan: bool             # whether to pause for plan approval (second HITL pause)

    # ---- long-term memory ----
    preferences: dict             # loaded from the Store: preferred currency / pay period / last country

    # ---- clarification (Step 2) ----
    clarity: dict                 # latest ClarityCheck from the model
    clarify_rounds: int           # how many times we have paused to ask
    qa_log: Annotated[list[dict], operator.add]   # every {question, answer} pair, appended
    normalized: dict              # NormalizedRequest the rest of the graph works from
    assumptions: Annotated[list[str], operator.add]

    # ---- planning (Step 3) ----
    plan: dict                    # SearchPlan
    plan_feedback: Optional[str]  # user edits from the plan-review pause, if any

    # ---- fetching (Step 3) ----
    messages: Annotated[list[AnyMessage], add_messages]  # tool-calling conversation with the model
    all_postings: list[dict]      # every deduped posting fetched so far (all attempts combined)
    postings: list[dict]          # the subset whose title matches the role (first relevance pass)
    postings_fetched: int         # raw results returned before dedupe
    postings_after_dedupe: int
    search_queries: list[str]     # human-readable log of every API call made
    retry_count: int              # broaden attempts used (max 2)
    errors: Annotated[list[str], operator.add]   # API / LLM failures, surfaced in run notes

    # ---- analysis (Step 4) ----
    batch_results: Annotated[list[dict], operator.add]  # one entry per Send() batch (fan-in)
    stats: dict                   # MarketStats computed in Python
    facts: list[dict]             # numbered evidence facts with n and confidence

    # ---- output (Step 5) ----
    brief: dict                   # MarketBrief
    brief_markdown: str


class BatchInput(TypedDict):
    """Payload each parallel `analyse_batch` worker receives via Send()."""
    batch_id: int
    role: str
    postings: list[dict[str, Any]]
