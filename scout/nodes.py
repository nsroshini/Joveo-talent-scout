"""Graph nodes and routing functions.

Each node takes the state and returns a partial update. Routing functions are pure, so the
two decisions the spec asks for (clarify or skip, enough postings or fetch again) are visible
in graph.py as conditional edges.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.config import get_store
from langgraph.types import Send, interrupt

from . import config, employers, fx, prompts, render, stats
from .llm import structured, with_tools
from .schemas import (
    BatchAnalysis,
    BriefDraft,
    ClarityCheck,
    HiringOutlook,
    Insight,
    MarketBrief,
    MarketStats,
    Recommendations,
    RunNotes,
    SalaryBand,
    SearchPlan,
)
from .state import BatchInput, ScoutState
from .tools import search_jobs

PREFS_NAMESPACE = ("user_preferences",)


# =========================================================================== memory
def load_preferences(state: ScoutState) -> dict:
    """Read long-term preferences (currency, pay period, last country) from the Store."""
    store = get_store()
    user_id = state["request"].get("user_id", "default")
    item = store.get(PREFS_NAMESPACE, user_id) if store else None
    prefs = dict(item.value) if item else {}
    # explicit values in this request win over remembered ones
    for key in ("currency", "pay_period"):
        if state["request"].get(key):
            prefs[key] = state["request"][key]
    return {"preferences": prefs, "clarify_rounds": 0, "retry_count": 0}


def save_preferences(state: ScoutState) -> dict:
    store = get_store()
    if not store:
        return {}
    user_id = state["request"].get("user_id", "default")
    prefs = dict(state.get("preferences", {}))
    prefs["last_country"] = state.get("normalized", {}).get("country_code")
    prefs.setdefault("pay_period", "annual")
    store.put(PREFS_NAMESPACE, user_id, prefs)
    return {}


# =========================================================================== step 1-2
def assess_clarity(state: ScoutState) -> dict:
    req = state["request"]
    prefs = state.get("preferences", {})
    qa = state.get("qa_log", [])
    rounds = state.get("clarify_rounds", 0)

    lines = [f"Hiring request: {json.dumps({k: v for k, v in req.items() if k != 'user_id' and v})}"]
    if prefs.get("last_country"):
        lines.append(f"This user's previous searches were in country '{prefs['last_country']}' (use only as a tie-breaker).")
    if qa:
        lines.append("Clarifying answers so far:")
        lines += [f"Q: {x['question']}\nA: {x['answer']}" for x in qa]
    if rounds >= config.MAX_CLARIFY_ROUNDS:
        lines.append("You have already asked the maximum number of times. Set is_clear=true and state assumptions.")

    check: ClarityCheck = structured(ClarityCheck).invoke(
        [SystemMessage(prompts.CLARITY_SYSTEM), HumanMessage("\n".join(lines))]
    )
    check.questions = [q for q in check.questions if q.strip()][:3]
    check.normalized.country_code = check.normalized.country_code.lower().strip()

    unsupported = check.normalized.country_code not in config.COUNTRY_CURRENCY
    if unsupported:
        check.is_clear = False
        supported = ", ".join(sorted(config.COUNTRY_CURRENCY))
        check.questions = [
            f"Which country and city should we search for '{req.get('location')}'? Supported countries: {supported}."
            if not check.normalized.country_code else
            f"Our jobs data source does not cover '{req.get('location')}'. Which location should we use? "
            f"Supported countries: {supported}."
        ]
    # Deterministic guard: the model sometimes waves through a bare generic title ("Engineer").
    # The LLM decides the subtle cases; this one is too important to the brief to leave to sampling.
    if not qa and _is_generic_role(req.get("role", "")):
        check.is_clear = False
        if not any(_mentions_role(q, req["role"]) for q in check.questions):
            check.questions = [_generic_role_question(req["role"])] + check.questions[:2]
        check.reasoning = f"'{req['role']}' alone covers several different occupations. " + (check.reasoning or "")
    # Same idea for location: a bare US state ("Texas") could mean the whole state or one metro.
    state_name = _bare_us_state(req.get("location", ""))
    if not qa and state_name:
        check.is_clear = False
        if not any(state_name.lower() in q.lower() for q in check.questions):
            check.questions = check.questions[:2] + [_state_question(state_name)]
        check.reasoning = (check.reasoning or "") + f" '{state_name}' could mean the whole state or one metro area."
    if not check.is_clear and not check.questions:
        check.questions = ["Could you make the role and location more specific?"]

    update = {"clarity": check.model_dump()}
    if rounds >= config.MAX_CLARIFY_ROUNDS and not check.is_clear:
        if unsupported:
            check.normalized.country_code = prefs.get("last_country") or "us"
        check.is_clear = True
        check.assumptions.append("Still ambiguous after clarification; proceeded with the most common interpretation.")
        update["clarity"] = check.model_dump()
    if check.is_clear:
        update["normalized"] = check.normalized.model_dump()
        update["assumptions"] = check.assumptions
    return update


GENERIC_ROLES = {
    "engineer": "software, civil, mechanical or electrical",
    "developer": "software (which stack?), web, mobile or real-estate",
    "manager": "product, project, engineering, sales or operations",
    "analyst": "data, business, financial or security",
    "consultant": "management, IT, HR or sales",
    "specialist": "which field (marketing, HR, IT, sales...)",
    "technician": "IT, lab, maintenance or HVAC",
    "designer": "product/UX, graphic or interior",
    "associate": "sales, legal, finance or retail",
    "executive": "sales, account or marketing",
    "officer": "compliance, loan, police or HR",
    "coordinator": "project, marketing, HR or logistics",
    "assistant": "executive, administrative, medical or teaching",
    "scientist": "data, research or lab",
}
_SENIORITY_WORDS = {"senior", "sr", "junior", "jr", "lead", "principal", "staff", "mid", "entry", "level", "head", "chief"}


def _role_core(role: str) -> set[str]:
    return {t for t in stats._tokens(role) if t not in _SENIORITY_WORDS}


def _is_generic_role(role: str) -> bool:
    core = _role_core(role)
    return len(core) == 1 and next(iter(core)).rstrip("s") in GENERIC_ROLES


def _mentions_role(question: str, role: str) -> bool:
    return bool(_role_core(role) & {t.rstrip("s") for t in stats._tokens(question)})


def _generic_role_question(role: str) -> str:
    word = next(iter(_role_core(role))).rstrip("s")
    return f"Which kind of {word} do you mean: {GENERIC_ROLES[word]}?"


US_STATE_METROS = {
    "alabama": "Birmingham or Huntsville", "alaska": "Anchorage", "arizona": "Phoenix or Tucson",
    "arkansas": "Little Rock", "california": "Los Angeles, San Francisco or San Diego", "colorado": "Denver",
    "connecticut": "Hartford or Stamford", "delaware": "Wilmington", "florida": "Miami, Tampa or Orlando",
    "georgia": "Atlanta", "hawaii": "Honolulu", "idaho": "Boise", "illinois": "Chicago",
    "indiana": "Indianapolis", "iowa": "Des Moines", "kansas": "Wichita or Kansas City", "kentucky": "Louisville",
    "louisiana": "New Orleans or Baton Rouge", "maine": "Portland", "maryland": "Baltimore",
    "massachusetts": "Boston", "michigan": "Detroit or Grand Rapids", "minnesota": "Minneapolis",
    "mississippi": "Jackson", "missouri": "St. Louis or Kansas City", "montana": "Billings",
    "nebraska": "Omaha", "nevada": "Las Vegas or Reno", "new hampshire": "Manchester", "new jersey": "Newark or Jersey City",
    "new mexico": "Albuquerque", "new york": "New York City or Buffalo", "north carolina": "Charlotte or Raleigh",
    "north dakota": "Fargo", "ohio": "Columbus, Cleveland or Cincinnati", "oklahoma": "Oklahoma City or Tulsa",
    "oregon": "Portland", "pennsylvania": "Philadelphia or Pittsburgh", "rhode island": "Providence",
    "south carolina": "Charleston or Columbia", "south dakota": "Sioux Falls", "tennessee": "Nashville or Memphis",
    "texas": "Houston, Dallas or Austin", "utah": "Salt Lake City", "vermont": "Burlington",
    "virginia": "Richmond or Arlington", "washington": "Seattle or Spokane", "west virginia": "Charleston",
    "wisconsin": "Milwaukee or Madison", "wyoming": "Cheyenne",
}
_COUNTRY_SUFFIXES = (", usa", ", us", ", united states", " usa", " us")


def _bare_us_state(location: str) -> str | None:
    """'Texas' / 'Texas, USA' -> 'Texas'; 'Austin, TX' or 'Washington DC' -> None."""
    loc = " ".join((location or "").lower().replace(".", "").split())
    for suffix in _COUNTRY_SUFFIXES:
        if loc.endswith(suffix):
            loc = loc[: -len(suffix)].strip(" ,")
            break
    return loc.title() if loc in US_STATE_METROS else None


def _state_question(state_name: str) -> str:
    return (f"Do you mean all of {state_name}, or one metro area such as "
            f"{US_STATE_METROS[state_name.lower()]}?")


def route_clarity(state: ScoutState) -> str:
    """Decision 1: is the request clear enough to plan a search?"""
    return "plan_search" if state["clarity"]["is_clear"] else "clarify"


def clarify(state: ScoutState) -> dict:
    """HITL pause #1. interrupt() stops the graph here; Command(resume=answers) restarts this node
    and interrupt() then returns the answers. Nothing before interrupt() has side effects, so the
    re-run on resume is safe."""
    questions = state["clarity"]["questions"]
    answers = interrupt({"type": "clarify", "questions": questions,
                         "reason": state["clarity"]["reasoning"]})
    if isinstance(answers, dict):
        answers = answers.get("answers", "")
    if isinstance(answers, list) and len(answers) == len(questions):
        pairs = [{"question": q, "answer": str(a).strip() or "(no answer)"} for q, a in zip(questions, answers)]
    else:  # one free-text reply covering all questions
        text = " ".join(map(str, answers)) if isinstance(answers, list) else str(answers or "")
        pairs = [{"question": " / ".join(questions), "answer": text.strip() or "(no answer)"}]
    return {"qa_log": pairs, "clarify_rounds": state.get("clarify_rounds", 0) + 1}


# =========================================================================== step 3: plan
def plan_search(state: ScoutState) -> dict:
    norm = state["normalized"]
    msg = [f"Request: {json.dumps(norm)}"]
    if state.get("plan_feedback"):
        msg.append(f"Previous plan: {json.dumps(state.get('plan'))}")
        msg.append(f"User feedback on that plan: {state['plan_feedback']}")
    plan: SearchPlan = structured(SearchPlan).invoke(
        [SystemMessage(prompts.PLAN_SYSTEM), HumanMessage("\n".join(msg))]
    )
    return {"plan": _sanitise_plan(plan, norm).model_dump(), "plan_feedback": None}


def _sanitise_plan(plan: SearchPlan, norm: dict) -> SearchPlan:
    plan.country_code = norm["country_code"]
    plan.title_variants = [t.strip() for t in plan.title_variants if t.strip()][:4] or [norm["role"]]
    plan.max_days_old = max(7, min(plan.max_days_old, 90))
    plan.target_postings = max(config.MIN_RELEVANT_POSTINGS, min(plan.target_postings, config.MAX_POSTINGS_TO_ANALYSE))
    return plan


APPROVE_WORDS = {"", "y", "yes", "ok", "okay", "approve", "approved", "go", "looks good", "lgtm"}


def review_plan(state: ScoutState) -> dict:
    """HITL pause #2 (optional): approve, edit the plan directly, or give feedback to re-plan."""
    if not state.get("review_plan"):
        return {}
    decision = interrupt({"type": "plan_review", "plan": state["plan"]})
    if isinstance(decision, dict) and decision.get("plan"):
        plan = _sanitise_plan(SearchPlan(**{**state["plan"], **decision["plan"]}), state["normalized"])
        return {"plan": plan.model_dump(), "plan_feedback": None,
                "qa_log": [{"question": "Approve the search plan?", "answer": "Edited the plan directly"}]}
    text = str(decision.get("feedback", "") if isinstance(decision, dict) else decision).strip()
    if text.lower() in APPROVE_WORDS:
        return {"plan_feedback": None, "qa_log": [{"question": "Approve the search plan?", "answer": "Approved"}]}
    return {"plan_feedback": text, "qa_log": [{"question": "Approve the search plan?", "answer": text}]}


def route_plan_review(state: ScoutState) -> str:
    return "plan_search" if state.get("plan_feedback") else "fetch_agent"


# =========================================================================== step 3: fetch
def fetch_agent(state: ScoutState) -> dict:
    """The model decides which search_jobs calls to make (titles, pages, dates, radius)."""
    new_msgs = []
    if not state.get("messages"):
        plan = state["plan"]
        new_msgs.append(HumanMessage(
            f"Search plan: {json.dumps(plan)}\nAim for about {plan['target_postings']} postings in total."
        ))
    history = list(state.get("messages", [])) + new_msgs
    try:
        ai = with_tools([search_jobs]).invoke([SystemMessage(prompts.FETCH_SYSTEM)] + history)
        if ai.tool_calls and len(ai.tool_calls) > config.MAX_TOOL_CALLS_PER_ATTEMPT:
            ai.tool_calls = ai.tool_calls[: config.MAX_TOOL_CALLS_PER_ATTEMPT]
        return {"messages": new_msgs + [ai]}
    except Exception as e:  # model down: collect() falls back to the planned searches
        return {"messages": new_msgs + [AIMessage("Model unavailable; using planned searches.")],
                "errors": [f"Fetch planning model failed ({type(e).__name__}); used the search plan directly."]}


def route_fetch(state: ScoutState) -> str:
    last = state["messages"][-1]
    return "tools" if isinstance(last, AIMessage) and last.tool_calls else "collect"


def _current_attempt(messages: list) -> list:
    """Messages since the latest HumanMessage (i.e. this fetch attempt)."""
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], HumanMessage):
            return messages[i + 1:]
    return messages


def collect(state: ScoutState) -> dict:
    """Gather tool results for this attempt, dedupe against earlier attempts, filter for relevance."""
    plan = state["plan"]
    tool_msgs = [m for m in _current_attempt(state["messages"]) if isinstance(m, ToolMessage)]
    raw, queries, errors = [], [], []
    for m in tool_msgs:
        raw.extend(m.artifact or [])
        queries.append(str(m.content))
        if str(m.content).startswith("ERROR") or m.status == "error":
            errors.append(str(m.content))

    if not tool_msgs:  # model made no tool calls: fall back to the plan, deterministically
        days = min(90, plan["max_days_old"] * (1 + state.get("retry_count", 0)))
        for title in plan["title_variants"]:
            content, artifact = search_jobs.func(title, plan["where"], plan["country_code"], days, 2)
            raw.extend(artifact)
            queries.append(content)
            if content.startswith("ERROR"):
                errors.append(content)

    all_postings = stats.dedupe(state.get("all_postings", []) + raw)
    variants = plan["title_variants"] + [state["normalized"]["role"]]
    relevant = [
        p for p in all_postings
        if stats.title_matches(p["title"], variants)
        or (len(stats._tokens(p.get("query", ""))) >= 2 and stats.title_matches(p["title"], [p["query"]]))
    ]
    return {
        "all_postings": all_postings,
        "postings": relevant,
        "postings_fetched": state.get("postings_fetched", 0) + len(raw),
        "postings_after_dedupe": len(all_postings),
        "search_queries": state.get("search_queries", []) + queries,
        "errors": errors,
    }


def route_enough(state: ScoutState):
    """Decision 2: enough postings? If not, broaden (max 2 retries). Otherwise fan out the
    analysis: one Send() per batch, run in parallel, results merged by the reducer."""
    postings = state.get("postings", [])
    if len(postings) < config.MIN_RELEVANT_POSTINGS and state.get("retry_count", 0) < config.MAX_FETCH_RETRIES:
        return "broaden"
    if not postings:
        return "merge_stats"
    recent_first = sorted(postings, key=lambda p: p.get("created") or "", reverse=True)
    to_analyse = recent_first[: config.MAX_POSTINGS_TO_ANALYSE]
    role = state["normalized"]["role"]
    return [
        Send("analyse_batch", {"batch_id": i // config.BATCH_SIZE, "role": role,
                               "postings": to_analyse[i: i + config.BATCH_SIZE]})
        for i in range(0, len(to_analyse), config.BATCH_SIZE)
    ]


def broaden(state: ScoutState) -> dict:
    attempt = state.get("retry_count", 0) + 1
    n = len(state.get("postings", []))
    hint = (
        "Add 2-3 broader or adjacent titles, drop seniority words, and widen max_days_old to 60."
        if attempt == 1 else
        "Search the wider region or the whole country (where=''), use max_days_old=90 and the most general title."
    )
    msg = (f"Only {n} relevant postings so far; we need at least {config.MIN_RELEVANT_POSTINGS}. "
           f"Broaden attempt {attempt} of {config.MAX_FETCH_RETRIES}: {hint}")
    return {
        "retry_count": attempt,
        "messages": [HumanMessage(msg)],
        "assumptions": [f"Only {n} relevant postings after attempt {attempt}; the search was broadened ({hint})"],
    }


# =========================================================================== step 4: analyse
def analyse_batch(batch: BatchInput) -> dict:
    """One parallel worker: relevance + skills for up to BATCH_SIZE postings."""
    ids = {p["id"] for p in batch["postings"]}
    compact = [
        {"posting_id": p["id"], "title": p["title"], "company": p["company"],
         "text": (p.get("description") or "")[:800]}
        for p in batch["postings"]
    ]
    try:
        result: BatchAnalysis = structured(BatchAnalysis).invoke([
            SystemMessage(prompts.ANALYSE_SYSTEM),
            HumanMessage(f"Target role: {batch['role']}\nPostings:\n{json.dumps(compact, ensure_ascii=False)}"),
        ])
        items = [r.model_dump() for r in result.postings if r.posting_id in ids]
        return {"batch_results": [{"batch_id": batch["batch_id"], "postings": items}]}
    except Exception as e:
        return {
            "batch_results": [{"batch_id": batch["batch_id"], "postings": [], "error": str(e)[:200]}],
            "errors": [f"Analysis batch {batch['batch_id']} failed ({type(e).__name__}); "
                       f"{len(ids)} postings counted for volume/pay but not for skills."],
        }


def merge_stats(state: ScoutState) -> dict:
    plan, prefs, req = state["plan"], state.get("preferences", {}), state["request"]
    currency = config.COUNTRY_CURRENCY[plan["country_code"]]
    period = "monthly" if prefs.get("pay_period") == "monthly" else "annual"
    errors = []
    wanted = (prefs.get("currency") or "").upper()
    conv = None
    if wanted and wanted not in ("LOCAL", currency):
        try:
            conv = fx.conversion(currency, wanted)
        except Exception as e:
            errors.append(f"Could not convert pay to {wanted} ({type(e).__name__}); pay is shown in {currency}.")
    market, facts, assumptions = stats.compute(
        state.get("postings", []), state.get("batch_results", []), currency, period,
        state["normalized"]["role"], plan["where"] or plan["country_code"].upper(), plan["max_days_old"],
        fx=conv, type_memory=employers.load_memory(),
    )
    employers.save_memory({employers.company_key(e["name"]): e["type"] for e in market["employers"]})
    if market.get("employers_known_type"):
        assumptions.append(f"{market['employers_known_type']} well-known employers were typed from a fixed list "
                           f"(e.g. TCS as service, Flipkart as product) rather than by the model.")
    if conv:
        assumptions.append(
            f"Postings state pay in {currency}; each salary was converted to {wanted} at 1 {currency} = "
            f"{fx.fmt_rate(conv['rate'])} {wanted} ({conv['origin']}, {conv['date']}) before the median and "
            f"middle 50% were computed. Period (hourly/monthly/annual) was detected in {currency} first.")
    title_dropped = state.get("postings_after_dedupe", 0) - len(state.get("postings", []))
    if title_dropped > 0:
        assumptions.insert(0, f"{title_dropped} deduplicated postings were excluded because their title matched none of "
                              f"the searched titles (e.g. engineer or scientist roles returned by keyword search).")
    descs = [p.get("description") or "" for p in state.get("postings", [])]
    if descs and sum(len(d) >= 495 for d in descs) / len(descs) > 0.5:
        assumptions.append("The jobs API returns only the first ~500 characters of each description, so skill counts "
                           "are a lower bound: a skill listed further down a posting is not seen.")
    return {"stats": market, "facts": facts, "assumptions": assumptions, "errors": errors}


# =========================================================================== step 5: brief
def write_brief(state: ScoutState) -> dict:
    s, facts, norm, plan = state["stats"], state["facts"], state["normalized"], state["plan"]
    location = plan["where"] or plan["country_code"].upper()
    errors = []

    draft = None
    if s["n_relevant"] > 0:
        signals = {
            "relevant_postings": s["n_relevant"], "posted_last_7_days": s["posted_last_7_days"],
            "unique_employers": s["unique_employers"], "pay_disclosure_share": s["pay_disclosure_share"],
            "retries_needed": state.get("retry_count", 0),
        }
        prompt = (
            f"Role: {norm['role']} | Location: {location} | Seniority: {norm.get('seniority') or 'all'}\n"
            f"FACTS:\n{json.dumps(facts, indent=1)}\n"
            f"SIGNALS: {json.dumps(signals)}\n"
            f"OBSERVED TITLES: {json.dumps(s['top_titles'])}"
        )
        try:
            draft = structured(BriefDraft).invoke([SystemMessage(prompts.BRIEF_SYSTEM), HumanMessage(prompt)])
        except Exception as e:
            errors.append(f"Brief writer model failed ({type(e).__name__}); used a template brief.")

    brief = assemble_brief(state, draft, location)
    md = render.to_markdown(brief)
    return {"brief": brief.model_dump(), "brief_markdown": md, "errors": errors}


def assemble_brief(state: ScoutState, draft: BriefDraft | None, location: str) -> MarketBrief:
    """Combine the model's wording with computed numbers. Any insight or summary whose numbers
    cannot be traced to a fact is replaced by the fact itself."""
    s, facts, norm = state["stats"], state["facts"], state["normalized"]
    by_id = {f["id"]: f for f in facts}
    all_statements = [f["statement"] for f in facts]

    insights, used = [], set()
    for d in (draft.insights if draft else []):
        f = by_id.get(d.fact_id)
        if not f or f["id"] in used:
            continue
        text = d.text if stats.numbers_are_traceable(d.text, [f["statement"]]) else f["statement"]
        insights.append(Insight(text=text, dimension=f["dimension"], confidence=f["confidence"],
                                n_postings=f["n"], fact_id=f["id"]))
        used.add(f["id"])
    for f in facts:  # make sure every dimension is covered, even if the model skipped it
        if len(insights) >= 7:
            break
        if f["id"] not in used and f["dimension"] not in {i.dimension for i in insights}:
            insights.append(Insight(text=f["statement"], dimension=f["dimension"], confidence=f["confidence"],
                                    n_postings=f["n"], fact_id=f["id"]))
            used.add(f["id"])

    summary = draft.summary if draft and stats.numbers_are_traceable(draft.summary, all_statements) else " ".join(
        f["statement"] for f in facts if f["id"] in ("D1", "C2")) or facts[0]["statement"]

    band, note = None, ""
    if s["n_with_pay"] >= 3 and s["salary_median"] is not None:
        band = SalaryBand(currency=s["currency"], period=s["period"], low=round(s["salary_p25"], -2),
                          median=round(s["salary_median"], -2), high=round(s["salary_p75"], -2),
                          n_postings=s["n_with_pay"])
        if s["n_with_pay"] < config.CONF_MEDIUM_N:
            note = f"Based on only {s['n_with_pay']} postings with stated pay; treat as directional."
    else:
        note = f"Not enough postings state pay ({s['n_with_pay']}) to recommend a band."

    observed = [t["name"] for t in s["top_titles"]]
    rec = Recommendations(
        suggested_job_title=(draft.suggested_job_title if draft else None) or (observed[0] if observed else norm["role"]),
        title_rationale=draft.title_rationale if draft else "Most common title among the postings.",
        salary_band=band, salary_note=note,
        top_skills=[x["name"] for x in s["top_skills"][:5]],
    )
    if draft:
        outlook = HiringOutlook(label=draft.outlook, reason=draft.outlook_reason)
    elif s["n_relevant"] == 0:
        outlook = HiringOutlook(label="Hard to fill", reason="No current postings were found, so there is no market benchmark; expect a slow, bespoke search.")
    else:
        outlook = HiringOutlook(label="Competitive", reason="Default used because the model was unavailable; review the facts above.")

    notes = RunNotes(
        questions_asked=state.get("qa_log", []),
        search_plan=state.get("plan"),
        search_queries=state.get("search_queries", []),
        retries_used=state.get("retry_count", 0),
        postings_fetched=state.get("postings_fetched", 0),
        postings_after_dedupe=state.get("postings_after_dedupe", 0),
        postings_analysed=s["skills_analysed_postings"],
        assumptions=list(dict.fromkeys(state.get("assumptions", []))),
        errors=list(dict.fromkeys(state.get("errors", []))),
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    if state.get("retry_count", 0) >= config.MAX_FETCH_RETRIES and s["n_relevant"] < config.MIN_RELEVANT_POSTINGS:
        notes.assumptions.append(
            f"Search was broadened {config.MAX_FETCH_RETRIES} times and still found only {s['n_relevant']} relevant postings; "
            "the brief continues with what was found and confidence is lowered accordingly."
        )

    return MarketBrief(role=norm["role"], location=location, summary=summary, insights=insights,
                       recommendations=rec, hiring_outlook=outlook,
                       market_stats=MarketStats(**s), run_notes=notes)
