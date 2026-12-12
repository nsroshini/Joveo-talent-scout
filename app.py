"""Minimal Streamlit UI. Run: streamlit run app.py

Handles both pauses: clarifying questions and (optionally) search-plan approval.
"""

from __future__ import annotations

import json

import streamlit as st

from scout.graph import build_graph
from scout.runner import Session, make_store

st.set_page_config(page_title="Talent Market Scout", page_icon="🔎", layout="wide")


@st.cache_resource
def shared():
    """One compiled graph + store per server process: the checkpointer keeps every thread, and the
    store keeps preferences across runs."""
    store = make_store()
    return build_graph(store=store), store


graph, store = shared()
ss = st.session_state
ss.setdefault("session", None)
ss.setdefault("result", None)

st.title("🔎 Talent Market Scout")
st.caption("Turns a hiring request into an evidence-backed market brief from live Adzuna job postings.")

with st.sidebar:
    st.subheader("Hiring request")
    with st.form("request"):
        role = st.text_input("Role", placeholder="e.g. Data Analyst")
        location = st.text_input("Location", placeholder="e.g. Bangalore")
        seniority = st.selectbox("Seniority (optional)", ["", "junior", "mid", "senior", "lead"])
        work_mode = st.selectbox("Work mode", ["any", "onsite", "remote", "hybrid"])
        pay_period = st.selectbox("Show pay as", ["annual", "monthly"])
        user = st.text_input("User id (for remembered preferences)", value="default")
        review = st.checkbox("Let me approve the search plan before fetching", value=True)
        go = st.form_submit_button("Research market", type="primary")

if go:
    if not role.strip() or not location.strip():
        st.sidebar.error("Role and location are required.")
    else:
        ss.session = Session(graph=graph, store=store)
        req = {"role": role, "location": location, "seniority": seniority or None, "work_mode": work_mode,
               "pay_period": pay_period, "user_id": user or "default"}
        with st.spinner("Reading the request..."):
            try:
                ss.result = ss.session.start({k: v for k, v in req.items() if v}, review_plan=review)
            except Exception as e:
                ss.result = {"status": "error", "error": str(e)}


def resume(value, label):
    with st.spinner(label):
        try:
            ss.result = ss.session.resume(value)
        except Exception as e:
            ss.result = {"status": "error", "error": str(e)}
    st.rerun()


res = ss.result
if res is None:
    st.info("Enter a role and location in the sidebar to start. Try an ambiguous one like **Engineer, Texas** "
            "to see the agent pause and ask.")
elif res["status"] == "error":
    st.error(f"The run stopped: {res['error']}")
elif res["status"] == "paused" and res["interrupt"]["type"] == "clarify":
    intr = res["interrupt"]
    st.subheader("⏸ The agent needs a bit more detail")
    st.caption(intr.get("reason", ""))
    with st.form("clarify"):
        answers = [st.text_input(q, key=f"a{i}") for i, q in enumerate(intr["questions"])]
        if st.form_submit_button("Continue", type="primary"):
            resume(answers, "Re-checking the request...")
elif res["status"] == "paused" and res["interrupt"]["type"] == "plan_review":
    plan = res["interrupt"]["plan"]
    st.subheader("⏸ Review the search plan")
    st.write(plan["rationale"])
    with st.form("plan"):
        titles = st.text_area("Title variants (one per line)", "\n".join(plan["title_variants"]))
        c1, c2, c3 = st.columns(3)
        where = c1.text_input("Where", plan["where"])
        days = c2.number_input("Max days old", 7, 90, int(plan["max_days_old"]))
        target = c3.number_input("Target postings", 30, 400, int(plan["target_postings"]))
        if st.form_submit_button("Approve and fetch", type="primary"):
            edited = {"title_variants": [t.strip() for t in titles.splitlines() if t.strip()],
                      "where": where, "max_days_old": int(days), "target_postings": int(target)}
            unchanged = all(edited[k] == plan[k] for k in edited)
            resume("approve" if unchanged else {"plan": edited},
                   "Fetching postings, analysing in parallel batches and writing the brief (about a minute)...")
else:
    brief = res["brief"]
    st.markdown(res["markdown"])
    c1, c2 = st.columns(2)
    c1.download_button("Download brief.md", res["markdown"], "brief.md")
    c2.download_button("Download brief.json", json.dumps(brief, indent=2, ensure_ascii=False), "brief.json")
    with st.expander("Raw JSON"):
        st.json(brief)
