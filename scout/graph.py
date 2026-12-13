"""The LangGraph StateGraph.

    START -> load_preferences -> assess_clarity --(clear?)--> plan_search
                                    ^      | no                    |
                                    |      v                       v
                                    +-- clarify (interrupt)    review_plan (interrupt, optional)
                                                                   | feedback -> plan_search
                                                                   v approved
                         +--------------------------------- fetch_agent <---------+
                         |  tool calls                        | no calls          |
                         v                                    v                   |
                       tools (ToolNode: search_jobs) ----> collect --(enough?)--> broaden
                                                              | yes / retries used up
                                                              v  Send() x N batches
                                                         analyse_batch (parallel)
                                                              v
                                                         merge_stats -> write_brief -> save_preferences -> END
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.memory import InMemoryStore

from . import nodes
from .state import ScoutState
from .tools import search_jobs


def build_graph(checkpointer=None, store=None):
    g = StateGraph(ScoutState)

    g.add_node("load_preferences", nodes.load_preferences)
    g.add_node("assess_clarity", nodes.assess_clarity)
    g.add_node("clarify", nodes.clarify)
    g.add_node("plan_search", nodes.plan_search)
    g.add_node("review_plan", nodes.review_plan)
    g.add_node("fetch_agent", nodes.fetch_agent)
    g.add_node("tools", ToolNode([search_jobs]))
    g.add_node("collect", nodes.collect)
    g.add_node("broaden", nodes.broaden)
    g.add_node("analyse_batch", nodes.analyse_batch)
    g.add_node("merge_stats", nodes.merge_stats)
    g.add_node("write_brief", nodes.write_brief)
    g.add_node("save_preferences", nodes.save_preferences)

    g.add_edge(START, "load_preferences")
    g.add_edge("load_preferences", "assess_clarity")
    # Decision 1: clarify or skip
    g.add_conditional_edges("assess_clarity", nodes.route_clarity, ["clarify", "plan_search"])
    g.add_edge("clarify", "assess_clarity")  # re-assess with the answers (handles vague answers)

    g.add_edge("plan_search", "review_plan")
    g.add_conditional_edges("review_plan", nodes.route_plan_review, ["plan_search", "fetch_agent"])

    g.add_conditional_edges("fetch_agent", nodes.route_fetch, ["tools", "collect"])
    g.add_edge("tools", "collect")
    # Decision 2: enough postings, or broaden and fetch again (max 2), then fan out analysis
    g.add_conditional_edges("collect", nodes.route_enough, ["broaden", "analyse_batch", "merge_stats"])
    g.add_edge("broaden", "fetch_agent")

    g.add_edge("analyse_batch", "merge_stats")
    g.add_edge("merge_stats", "write_brief")
    g.add_edge("write_brief", "save_preferences")
    g.add_edge("save_preferences", END)

    return g.compile(checkpointer=checkpointer or MemorySaver(), store=store or InMemoryStore())


CHECKPOINT_DB = Path(__file__).resolve().parent.parent / "data" / "checkpoints.sqlite"


def sqlite_checkpointer(path: Path | None = None):
    """Checkpoints on disk, so a paused run survives a page reload or an app restart on the same
    machine. Streamlit serves each session on its own thread, hence check_same_thread=False
    (SqliteSaver serialises access with its own lock)."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    path = Path(path or CHECKPOINT_DB)
    path.parent.mkdir(exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))
