"""Streamlit UI. Run: streamlit run app.py

Handles both pauses: clarifying questions and (optionally) search-plan approval.
Styling and the brief layout live in ui.py; the agent itself is in scout/.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent


def code_version() -> str:
    """Hash of the app's own source (scout/*.py and ui.py)."""
    files = sorted((ROOT / "scout").glob("*.py")) + [ROOT / "ui.py"]
    return hashlib.sha1(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]


# After a redeploy the server process can keep old copies of our modules in memory, so new code
# would not run until a reboot. When the code changes, drop them so the imports below load it.
VERSION = code_version()
if getattr(sys, "_talent_scout_version", None) != VERSION:
    for name in [m for m in sys.modules if m in ("ui", "scout") or m.startswith("scout.")]:
        del sys.modules[name]
    sys._talent_scout_version = VERSION

import ui  # noqa: E402
from scout.catalog import LOCATIONS, ROLES  # noqa: E402
from scout.config import CURRENCIES  # noqa: E402
from scout.fx import CURRENCY_NAMES  # noqa: E402
from scout.graph import build_graph  # noqa: E402
from scout.runner import Session, make_store  # noqa: E402

st.set_page_config(page_title="Talent Market Scout", page_icon="🔎", layout="wide")
ui.inject_css()


@st.cache_resource
def shared(version: str):
    """One compiled graph + store per code version (the argument is the cache key): the
    checkpointer keeps every thread, and the store keeps preferences across runs."""
    store = make_store()
    return build_graph(store=store), store


graph, store = shared(VERSION)
ss = st.session_state
ss.setdefault("session", None)
ss.setdefault("result", None)

# ------------------------------------------------------------------ sidebar: the hiring request
with st.sidebar:
    ui.html('<div class="ts-side-eyebrow">New research</div><div class="ts-side-title">Hiring request</div>')
    with st.form("request"):
        role = st.selectbox("Role", ROLES, index=None, accept_new_options=True,
                            placeholder="Pick or type a role",
                            help="Scroll the list or start typing to filter it. Not listed? Type it and press Enter.")
        location = st.selectbox("Location", LOCATIONS, index=None, accept_new_options=True,
                                placeholder="Pick or type a location",
                                help="Cities, states and countries Adzuna covers. Not listed? Type it and press Enter.")
        c1, c2 = st.columns(2)
        seniority = c1.selectbox("Seniority", ["junior", "mid", "senior", "lead"], index=None, placeholder="Any")
        work_mode = c2.selectbox("Work mode", ["any", "onsite", "remote", "hybrid"])
        c3, c4 = st.columns(2)
        currency = c3.selectbox("Pay currency", ["LOCAL"] + CURRENCIES,
                                format_func=lambda c: "Local" if c == "LOCAL" else f"{c} · {CURRENCY_NAMES.get(c, c)}",
                                help="Local keeps the currency the postings use. Any other choice converts each "
                                     "salary at the latest ECB rate before the median and band are computed.")
        pay_period = c4.selectbox("Show pay as", ["annual", "monthly"])
        review = st.toggle("Approve the search plan before fetching", value=True)
        user = st.text_input("User id (optional)", placeholder="default",
                             help="Preferences such as pay period and currency are remembered per user id "
                                  "across runs. Leave it empty to use the shared 'default' profile.")
        go = st.form_submit_button("Research market", type="primary")

if go:
    role, location = (role or "").strip(), (location or "").strip()
    if not role or not location:
        st.sidebar.error("Pick a role and a location first.")
    else:
        ss.session = Session(graph=graph, store=store)
        req = {"role": role, "location": location, "seniority": seniority or None, "work_mode": work_mode,
               "pay_period": pay_period, "currency": currency, "user_id": user or "default"}
        with st.spinner("Reading the request..."):
            try:
                ss.result = ss.session.start({k: v for k, v in req.items() if v}, review_plan=review)
            except Exception as e:
                ss.result = {"status": "error", "error": str(e)}


BACK_LABELS = {"clarify": "Back to the questions", "plan_review": "Back to the search plan"}


def go_back(after_error: bool = False):
    """Previous pause if there is one, otherwise the start page (the sidebar keeps the request).
    After an error, return to the pause where it happened."""
    prev = None
    if ss.session:
        try:
            prev = ss.session.reopen() if after_error else ss.session.back()
        except Exception:
            prev = None
    ss.result = prev
    if prev is None:
        ss.session = None
    st.rerun()


def back_button(key: str, after_error: bool = False):
    if after_error:
        label = "Back" if ss.session and ss.session.history else "Back to start"
    else:
        kind = ss.session.previous_kind() if ss.session else None
        label = BACK_LABELS.get(kind, "Back to start")
    if st.button(label, key=key, icon=":material/arrow_back:"):
        go_back(after_error)


def resume(value, label):
    with st.spinner(label):
        try:
            ss.result = ss.session.resume(value)
        except Exception as e:
            ss.result = {"status": "error", "error": str(e)}
    st.rerun()


# ------------------------------------------------------------------ main area
ui.hero()
res = ss.result

if res is None:
    ui.welcome()

elif res["status"] == "error":
    st.error(f"The run stopped: {res['error']}")
    back_button("back_error", after_error=True)

elif res["status"] == "paused" and res["interrupt"]["type"] == "clarify":
    intr = res["interrupt"]
    ui.pause_panel("The agent needs a bit more detail", intr.get("reason") or "Answer below to continue.")
    before = ss.session.previous_answer() or []
    with st.form("clarify"):
        answers = [st.text_input(q, key=f"a{len(ss.session.history)}_{i}", placeholder="Your answer",
                                 value=before[i] if isinstance(before, list) and i < len(before) else "")
                   for i, q in enumerate(intr["questions"])]
        if st.form_submit_button("Continue", type="primary"):
            resume(answers, "Re-checking the request...")
    back_button("back_clarify")

elif res["status"] == "paused" and res["interrupt"]["type"] == "plan_review":
    plan = res["interrupt"]["plan"]
    ui.pause_panel("Review the search plan", plan["rationale"])
    with st.form("plan"):
        titles = st.text_area("Job titles to search (one per line)", "\n".join(plan["title_variants"]))
        c1, c2, c3 = st.columns(3)
        where = c1.text_input("Where", plan["where"])
        days = c2.number_input("Posted within (days)", 7, 90, int(plan["max_days_old"]))
        target = c3.number_input("Target postings", 30, 400, int(plan["target_postings"]))
        if st.form_submit_button("Approve and fetch postings", type="primary"):
            edited = {"title_variants": [t.strip() for t in titles.splitlines() if t.strip()],
                      "where": where, "max_days_old": int(days), "target_postings": int(target)}
            unchanged = all(edited[k] == plan[k] for k in edited)
            resume("approve" if unchanged else {"plan": edited},
                   "Fetching postings, analysing them in parallel batches and writing the brief (about a minute)...")
    back_button("back_plan")

else:
    brief = res["brief"]
    back_button("back_top")
    ui.brief(brief)

    ui.section("Transparency", "Run notes")
    notes = res["markdown"].split("## Run notes", 1)[-1]
    with st.expander("Questions asked, search plan, API calls and assumptions"):
        st.markdown(notes)

    c1, c2, _ = st.columns([1, 1, 2])
    c1.download_button("Download brief (.md)", res["markdown"], "brief.md", width="stretch")
    c2.download_button("Download brief (.json)", json.dumps(brief, indent=2, ensure_ascii=False), "brief.json",
                       width="stretch")

ui.footer()
