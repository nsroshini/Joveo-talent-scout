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
    """One agent run on one thread. `start()`/`resume()` run until the graph pauses or finishes.

    Every result is kept in `history` with the checkpoint it came from, so `back()` can return to
    an earlier pause. `back()` forks the thread from that checkpoint (LangGraph time travel): it
    copies the checkpoint into a new branch without the answer saved there, and re-enters the
    pause, so the next answer replaces the old one. Re-entering a pause runs no LLM or API call.
    """

    def __init__(self, graph=None, store=None, thread_id: str | None = None):
        self.store = store or make_store()
        self.graph = graph or build_graph(store=self.store)
        self.thread_id = thread_id or str(uuid.uuid4())
        self.config = {
            "configurable": {"thread_id": self.thread_id},
            "max_concurrency": config.MAX_PARALLEL_LLM_CALLS,
            "recursion_limit": 60,
        }
        self.history: list[dict] = []   # [{"result", "checkpoint", "answer"}], oldest first

    @classmethod
    def restore(cls, graph, store, thread_id: str) -> "Session | None":
        """Reopen a run saved by the checkpointer (e.g. after a page reload), at its latest pause
        or its finished brief. Earlier pauses are not restored, so Back starts from here."""
        session = cls(graph=graph, store=store, thread_id=thread_id)
        snap = graph.get_state(session.config)
        if not snap.values:
            return None
        if snap.interrupts:
            out = {"status": "paused", "interrupt": snap.interrupts[0].value}
        elif snap.values.get("brief") and not snap.next:
            out = {"status": "done", "brief": snap.values["brief"], "markdown": snap.values["brief_markdown"]}
        else:
            return None                                # stopped mid-run (e.g. an error): nothing to show
        session.history.append({"result": out, "checkpoint": snap.config["configurable"], "answer": None})
        return session

    def start(self, request: dict, review_plan: bool = False) -> dict:
        return self._run({"request": request, "review_plan": review_plan}, self.config)

    def resume(self, value) -> dict:
        if self.history:
            self.history[-1]["answer"] = value
        return self._run(Command(resume=value), self.config)

    def can_go_back(self) -> bool:
        return len(self.history) > 1

    def back(self) -> dict | None:
        """Return to the previous pause (with the answer given there), or None if there is none."""
        if not self.can_go_back():
            return None
        self.history.pop()
        return self.reopen()

    def reopen(self) -> dict | None:
        """Re-enter the latest pause, e.g. after a resume failed part-way."""
        if not self.history:
            return None
        entry = self.history[-1]
        # A new checkpoint on top of the paused one: same state, no saved answer. Then run up to
        # the pause again (the paused node interrupts straight away).
        self.graph.update_state({"configurable": dict(entry["checkpoint"])}, {})
        result = self.graph.invoke(None, self.config)
        if not result.get("__interrupt__"):
            raise RuntimeError("Going back did not stop at the earlier pause.")
        entry["checkpoint"] = self.graph.get_state(self.config).config["configurable"]
        return entry["result"]

    def previous_kind(self) -> str | None:
        """Type of the pause `back()` would return to: 'clarify', 'plan_review' or None."""
        if not self.can_go_back():
            return None
        return self.history[-2]["result"].get("interrupt", {}).get("type")

    def previous_answer(self):
        """What the user answered last time at the current pause, if they came back to it."""
        return self.history[-1].get("answer") if self.history else None

    def _run(self, payload, cfg) -> dict:
        result = self.graph.invoke(payload, cfg)
        interrupts = result.get("__interrupt__")
        if interrupts:
            out = {"status": "paused", "interrupt": interrupts[0].value}
        else:
            persist_store(self.store)
            out = {"status": "done", "brief": result["brief"], "markdown": result["brief_markdown"]}
        checkpoint = self.graph.get_state(self.config).config["configurable"]
        self.history.append({"result": out, "checkpoint": checkpoint, "answer": None})
        return out

    def state(self) -> dict:
        return self.graph.get_state(self.config).values
