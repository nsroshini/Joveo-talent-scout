"""Helpers shared by the CLI and the Streamlit app: run, pause, resume, persist memory."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from . import config
from .graph import build_graph
from .nodes import PREFS_NAMESPACE

PREFS_FILE = Path(__file__).resolve().parent.parent / "data" / "preferences.json"


def make_store() -> InMemoryStore:
    """InMemoryStore seeded from a JSON file, so preferences survive across runs/restarts."""
    store = InMemoryStore()
    if PREFS_FILE.exists():
        for user_id, value in json.loads(PREFS_FILE.read_text()).items():
            store.put(PREFS_NAMESPACE, user_id, value)
    return store


def persist_store(store: InMemoryStore) -> None:
    PREFS_FILE.parent.mkdir(exist_ok=True)
    items = store.search(PREFS_NAMESPACE, limit=1000)
    PREFS_FILE.write_text(json.dumps({it.key: it.value for it in items}, indent=2))


class Session:
    """One agent run on one thread. `step()` runs until the graph pauses or finishes."""

    def __init__(self, graph=None, store=None):
        self.store = store or make_store()
        self.graph = graph or build_graph(store=self.store)
        self.thread_id = str(uuid.uuid4())
        self.config = {
            "configurable": {"thread_id": self.thread_id},
            "max_concurrency": config.MAX_PARALLEL_LLM_CALLS,
            "recursion_limit": 60,
        }

    def start(self, request: dict, review_plan: bool = False) -> dict:
        return self._run({"request": request, "review_plan": review_plan})

    def resume(self, value) -> dict:
        return self._run(Command(resume=value))

    def _run(self, payload) -> dict:
        result = self.graph.invoke(payload, self.config)
        interrupts = result.get("__interrupt__")
        if interrupts:
            return {"status": "paused", "interrupt": interrupts[0].value}
        persist_store(self.store)
        return {"status": "done", "brief": result["brief"], "markdown": result["brief_markdown"]}

    def state(self) -> dict:
        return self.graph.get_state(self.config).values
