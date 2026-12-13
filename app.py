"""Streamlit UI. Run: streamlit run app.py

Handles both pauses: clarifying questions and (optionally) search-plan approval.
Styling and the brief layout live in ui.py; the agent itself is in scout/.
"""

from __future__ import annotations

import json
import sys

import streamlit as st

from scout.version import code_version  # noqa: E402  (purged below with the rest of scout)

# After a redeploy the server process can keep old copies of our modules in memory, so new code
# would not run until a reboot. When the code changes, drop them so the imports below load it.
VERSION = code_version()
if getattr(sys, "_talent_scout_version", None) != VERSION:
    for name in [m for m in sys.modules if m in ("ui", "scout") or m.startswith("scout.")]:
        del sys.modules[name]
    sys._talent_scout_version = VERSION

import ui  # noqa: E402
from scout.catalog import LOCATIONS, ROLES  # noqa: E402
from scout import adzuna, config  # noqa: E402
from scout.config import CURRENCIES  # noqa: E402
from scout.fx import CURRENCY_NAMES  # noqa: E402
from scout.graph import build_graph, sqlite_checkpointer  # noqa: E402
from scout.pdf import to_pdf  # noqa: E402
from scout.runner import Session, make_store  # noqa: E402

st.set_page_config(page_title="Talent Market Scout", page_icon="🔎", layout="wide")
ui.inject_css()


@st.cache_resource
def shared(version: str):
    """One compiled graph + store per code version (the argument is the cache key): the
    checkpointer keeps every thread, and the store keeps preferences across runs."""
    store = make_store()
    return build_graph(checkpointer=sqlite_checkpointer(), store=store), store


graph, store = shared(VERSION)
ss = st.session_state
ss.setdefault("session", None)
ss.setdefault("result", None)
ss.setdefault("searches", 0)        # searches started in this browser session (quota guard)
ss.setdefault("unlocked", False)    # access code entered
ss.setdefault("briefs", {})         # thread id -> finished brief, for the compare view
ss.setdefault("view", "run")        # "run" or "compare"


def set_run_in_url(thread_id: str | None) -> None:
    """Keep the run id in the URL, so reloading the page reopens the run from its checkpoint."""
    if thread_id:
        st.query_params["run"] = thread_id
    elif "run" in st.query_params:
        del st.query_params["run"]


# A reload starts a new browser session: pick the run up again from the checkpointer.
if ss.session is None and st.query_params.get("run"):
    try:
        restored = Session.restore(graph, store, st.query_params["run"])
    except Exception:
        restored = None
    if restored:
        ss.session, ss.result = restored, restored.history[-1]["result"]
    else:
        set_run_in_url(None)

# Finished briefs are kept for the compare view (recorded before the sidebar draws its button).
if ss.session and ss.result and ss.result.get("status") == "done":
    ss.briefs[ss.session.thread_id] = ss.result["brief"]


def searches_left() -> int | None:
    """None means unlimited (access code entered)."""
    return None if ss.unlocked else max(0, config.SEARCHES_PER_SESSION - ss.searches)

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

    left = searches_left()
    today = adzuna.calls_today()
    ui.html(f'<div class="ts-quota">{"Unlimited searches (access code)" if left is None else f"{left} of {config.SEARCHES_PER_SESSION} searches left in this session"}'
            f'<br>Live Adzuna calls today: {today} of {config.ADZUNA_DAILY_CALL_CAP} · repeats within 24h are free</div>')
    if left == 0 and config.APP_ACCESS_CODE:
        code = st.text_input("Access code", type="password", help="Lifts the per-session search limit.")
        if code:
            if code == config.APP_ACCESS_CODE:
                ss.unlocked = True
                st.rerun()
            st.error("That code is not right.")
    if len(ss.briefs) >= 2:
        if st.button("Compare two briefs", icon=":material/compare_arrows:", width="stretch"):
            ss.view = "compare"
            st.rerun()

if go:
    role, location = (role or "").strip(), (location or "").strip()
    if not role or not location:
        st.sidebar.error("Pick a role and a location first.")
    elif searches_left() == 0:
        st.sidebar.error("This session has used its searches"
                         + (". Enter the access code above to continue." if config.APP_ACCESS_CODE else "."))
    else:
        ss.searches += 1
        ss.view = "run"
        ss.session = Session(graph=graph, store=store)
        set_run_in_url(ss.session.thread_id)
        req = {"role": role, "location": location, "seniority": seniority or None, "work_mode": work_mode,
               "pay_period": pay_period, "currency": currency, "user_id": user or "default"}
        with st.spinner("Reading the request..."):
            try:
                ss.result = ss.session.start({k: v for k, v in req.items() if v}, review_plan=review)
            except Exception as e:
                ss.result = {"status": "error", "error": str(e)}
        st.rerun()   # redraw the sidebar too (searches left, compare button)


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
        set_run_in_url(None)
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

if ss.view == "compare" and len(ss.briefs) >= 2:
    ui.section("Side by side", "Compare two briefs")
    options = list(ss.briefs)
    label = {k: f'{b["role"]} · {b["location"]}' for k, b in ss.briefs.items()}
    c1, c2 = st.columns(2)
    first = c1.selectbox("First brief (sets the currency)", options, format_func=label.get, index=len(options) - 2)
    second = c2.selectbox("Second brief", options, format_func=label.get, index=len(options) - 1)
    if first == second:
        st.info("Pick two different briefs.")
    else:
        ui.compare(ss.briefs[first], ss.briefs[second])
    if st.button("Back to the brief", icon=":material/arrow_back:"):
        ss.view = "run"
        st.rerun()

elif res is None:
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

    c0, c1, c2, _ = st.columns([1, 1, 1, 1])
    try:
        c0.download_button("Download brief (.pdf)", to_pdf(res["markdown"]), "brief.pdf", "application/pdf",
                           width="stretch", type="primary")
    except Exception as e:  # a PDF problem must not hide the brief
        c0.caption(f"PDF unavailable ({type(e).__name__})")
    c1.download_button("Download brief (.md)", res["markdown"], "brief.md", width="stretch")
    c2.download_button("Download brief (.json)", json.dumps(brief, indent=2, ensure_ascii=False), "brief.json",
                       width="stretch")

ui.footer(VERSION)
