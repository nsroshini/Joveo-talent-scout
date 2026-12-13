"""End-to-end graph test with the LLM and Adzuna faked: checks routing, interrupt/resume,
the broaden loop, Send fan-out and brief assembly, without API keys or cost."""

import itertools

import pytest
from langchain_core.messages import AIMessage

from scout import adzuna, nodes, schemas
from scout.runner import Session
from scout.graph import build_graph
from langgraph.store.memory import InMemoryStore

_ids = itertools.count()


FAKE_TYPES = {"Co0": "product", "Co1": "product", "Co2": "service"}


class FakeStructured:
    def __init__(self, schema):
        self.schema = schema

    def invoke(self, messages):
        text = messages[-1].content
        if self.schema is schemas.ClarityCheck:
            answered = "Software" in text or "software" in text
            vague_role = '"role": "Engineer"' in text and not answered
            return schemas.ClarityCheck(
                is_clear=not vague_role, reasoning="test",
                questions=["Which kind of engineer: software, civil or mechanical?"] if vague_role else [],
                normalized=schemas.NormalizedRequest(
                    role="Software Engineer" if answered else ("Engineer" if vague_role else "Data Analyst"),
                    location="Texas" if "Texas" in text else "Bangalore",
                    country_code="us" if "Texas" in text else "in"),
            )
        if self.schema is schemas.SearchPlan:
            return schemas.SearchPlan(title_variants=["Software Engineer"] if "Software" in text else ["Data Analyst"],
                                      where="Texas" if "Texas" in text else "Bangalore",
                                      country_code="xx", max_days_old=30, target_postings=100, rationale="r")
        if self.schema is schemas.BatchAnalysis:
            import json
            posts = json.loads(text.split("Postings:\n", 1)[1])
            return schemas.BatchAnalysis(postings=[
                schemas.PostingAnalysis(posting_id=p["posting_id"], relevant=True, skills=["Python", "postgres"],
                                        employer_type=FAKE_TYPES.get(p["company"], "other"))
                for p in posts])
        if self.schema is schemas.BriefDraft:
            return schemas.BriefDraft(
                summary="Demand is strong with 999 roles.",  # untraceable number -> must be replaced
                insights=[schemas.InsightDraft(fact_id="D1", text="Plenty of openings."),
                          schemas.InsightDraft(fact_id="C2", text="Pay median is 12345.")],  # untraceable
                suggested_job_title="Software Engineer", title_rationale="most common",
                outlook="Competitive", outlook_reason="many employers")
        raise AssertionError(self.schema)


class FakeToolModel:
    def invoke(self, messages):
        last = messages[-1].content
        what = "Software Engineer" if "Software" in str(messages) else "Data Analyst"
        return AIMessage("", tool_calls=[{"name": "search_jobs", "id": f"c{next(_ids)}",
                                          "args": {"what": what, "where": "", "country": "us", "pages": 1}}])


def fake_search_page(what, where, country, page=1, max_days_old=30, distance_km=None, results_per_page=50):
    n = fake_search_page.per_call
    return {"count": n, "results": [
        {"id": f"{what}-{max_days_old}-{next(_ids)}", "title": f"Senior {what}", "company": {"display_name": f"Co{i % 7}"},
         "location": {"display_name": f"Austin {next(_ids)}"}, "created": "2026-12-08T00:00:00Z",
         "salary_min": 90000 + 1000 * i, "salary_max": 120000 + 1000 * i, "salary_is_predicted": "0",
         "description": "Python and Postgres"} for i in range(n)]}


@pytest.fixture(autouse=True)
def fakes(monkeypatch, tmp_path):
    monkeypatch.setattr("scout.employers.MEMORY_FILE", tmp_path / "employer_types.json")
    monkeypatch.setattr(nodes, "structured", lambda schema: FakeStructured(schema))
    monkeypatch.setattr(nodes, "with_tools", lambda tools: FakeToolModel())
    monkeypatch.setattr(adzuna, "search_page", fake_search_page)
    monkeypatch.setattr(adzuna.config, "ADZUNA_APP_ID", "x")
    fake_search_page.per_call = 45


def new_session():
    store = InMemoryStore()
    s = Session(graph=build_graph(store=store), store=store)
    return s


def test_clear_request_goes_straight_through(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    s = new_session()
    r = s.start({"role": "Data Analyst", "location": "Bangalore"})
    assert r["status"] == "done"
    b = r["brief"]
    assert b["run_notes"]["questions_asked"] == []
    assert b["market_stats"]["n_relevant"] == 45
    # untraceable LLM numbers were replaced by the computed fact
    assert "999" not in b["summary"]
    assert all("12345" not in i["text"] for i in b["insights"])
    assert b["recommendations"]["top_skills"][:2] == ["PostgreSQL", "Python"]
    assert b["recommendations"]["salary_band"]["n_postings"] == 45
    s = b["market_stats"]
    assert len(s["employers"]) == 7 and sum(e["count"] for e in s["employers"]) == 45
    assert {e["name"]: e["type"] for e in s["employers"]}["Co2"] == "service"
    assert s["employer_mix"] == {"product": 14, "service": 7, "other": 24}   # Co0, Co1 / Co2 / Co3-Co6
    assert "## Who is hiring" in r["markdown"]


def test_ambiguous_request_pauses_and_resumes_with_plan_review(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    s = new_session()
    r = s.start({"role": "Engineer", "location": "Texas"}, review_plan=True)
    assert r["status"] == "paused" and r["interrupt"]["type"] == "clarify"
    r = s.resume(["Software engineer"])
    assert r["status"] == "paused" and r["interrupt"]["type"] == "plan_review"
    assert r["interrupt"]["plan"]["country_code"] == "us"  # sanitised to the normalized country
    r = s.resume("approve")
    assert r["status"] == "done"
    qa = r["brief"]["run_notes"]["questions_asked"]
    assert qa[0]["answer"] == "Software engineer" and qa[1]["answer"] == "Approved"


def test_too_few_postings_broadens_twice_then_continues(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    fake_search_page.per_call = 4
    s = new_session()
    r = s.start({"role": "Data Analyst", "location": "Bangalore"})
    assert r["status"] == "done"
    notes = r["brief"]["run_notes"]
    assert notes["retries_used"] == 2
    assert r["brief"]["market_stats"]["n_relevant"] == 12  # 3 attempts x 4
    assert any("broadened 2 times" in a for a in notes["assumptions"])
    assert all(i["confidence"] == "Medium" or i["confidence"] == "Low" for i in r["brief"]["insights"])


def test_api_failure_does_not_crash(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)

    def boom(*a, **k):
        raise adzuna.AdzunaError("Adzuna HTTP 429")
    monkeypatch.setattr(adzuna, "search_page", boom)
    s = new_session()
    r = s.start({"role": "Data Analyst", "location": "Bangalore"})
    assert r["status"] == "done"
    assert r["brief"]["market_stats"]["n_relevant"] == 0
    assert r["brief"]["hiring_outlook"]["label"] == "Hard to fill"
    assert r["brief"]["run_notes"]["errors"]


def test_large_volume_is_batched(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    fake_search_page.per_call = 250
    s = new_session()
    r = s.start({"role": "Data Analyst", "location": "Bangalore"})
    st = s.state()
    assert len(st["batch_results"]) == 7   # 250 postings / 40 per batch
    assert r["brief"]["run_notes"]["postings_analysed"] == 250


def test_generic_role_always_pauses_even_if_model_says_clear(monkeypatch):
    """The model once waved 'Engineer' through live; the deterministic guard must still ask."""
    class AlwaysClear:
        def invoke(self, messages):
            return schemas.ClarityCheck(is_clear=True, reasoning="looks fine", questions=[],
                                        normalized=schemas.NormalizedRequest(
                                            role="Software Engineer", location="Texas", country_code="us"))
    monkeypatch.setattr(nodes, "structured", lambda schema: AlwaysClear())
    out = nodes.assess_clarity({"request": {"role": "Senior Engineer", "location": "Texas"}})
    assert out["clarity"]["is_clear"] is False
    assert "engineer" in out["clarity"]["questions"][0].lower()
    # a specific role is left to the model
    out = nodes.assess_clarity({"request": {"role": "Data Analyst", "location": "Bangalore"}})
    assert out["clarity"]["is_clear"] is True
    # once the user has answered, the guard steps aside
    out = nodes.assess_clarity({"request": {"role": "Engineer", "location": "Texas"},
                                "qa_log": [{"question": "Which kind?", "answer": "software"}], "clarify_rounds": 1})
    assert out["clarity"]["is_clear"] is True


def test_bare_us_state_always_asks_whole_state_or_metro(monkeypatch):
    class AlwaysClear:
        def invoke(self, messages):
            return schemas.ClarityCheck(is_clear=True, reasoning="ok", questions=[],
                                        normalized=schemas.NormalizedRequest(
                                            role="Data Analyst", location="Texas", country_code="us"))
    monkeypatch.setattr(nodes, "structured", lambda schema: AlwaysClear())
    for loc in ["Texas", "Texas, USA", "texas, us"]:
        out = nodes.assess_clarity({"request": {"role": "Data Analyst", "location": loc}})
        assert out["clarity"]["is_clear"] is False, loc
        assert "Houston" in out["clarity"]["questions"][-1]
    for loc in ["Austin, TX, USA", "Bangalore, India", "Washington DC", "New York City, NY, USA"]:
        out = nodes.assess_clarity({"request": {"role": "Data Analyst", "location": loc}})
        assert out["clarity"]["is_clear"] is True, loc


def test_chosen_currency_converts_pay(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    monkeypatch.setattr(nodes.fx, "rates", lambda: ({"EUR": 1.0, "USD": 1.0, "INR": 100.0}, "2026-12-11", "test rates"))
    local = new_session().start({"role": "Data Analyst", "location": "Bangalore"})["brief"]
    usd = new_session().start({"role": "Data Analyst", "location": "Bangalore", "currency": "USD"})["brief"]
    assert local["market_stats"]["currency"] == "INR"
    s = usd["market_stats"]
    assert s["currency"] == "USD" and s["fx_rate"] == 0.01
    assert s["salary_median"] == local["market_stats"]["salary_median"] / 100
    assert usd["recommendations"]["salary_band"]["currency"] == "USD"
    assert any("converted to USD" in a for a in usd["run_notes"]["assumptions"])


def test_local_choice_skips_conversion(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    b = new_session().start({"role": "Data Analyst", "location": "Bangalore", "currency": "LOCAL"})["brief"]
    assert b["market_stats"]["currency"] == "INR" and b["market_stats"]["fx_rate"] is None


def test_back_returns_to_previous_pause_and_forks(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    s = new_session()
    r = s.start({"role": "Engineer", "location": "Texas"}, review_plan=True)
    assert r["interrupt"]["type"] == "clarify" and not s.can_go_back()
    r = s.resume(["Software engineer"])
    assert r["interrupt"]["type"] == "plan_review" and s.can_go_back()

    r = s.back()                                   # plan review -> clarify, with the old answer kept
    assert r["interrupt"]["type"] == "clarify"
    assert s.previous_answer() == ["Software engineer"]

    r = s.resume(["Software engineer, backend"])   # a new answer forks from the clarify checkpoint
    assert r["interrupt"]["type"] == "plan_review"
    r = s.resume("approve")
    assert r["status"] == "done"
    qa = r["brief"]["run_notes"]["questions_asked"]
    assert [q["answer"] for q in qa] == ["Software engineer, backend", "Approved"]   # old answer gone

    r = s.back()                                   # results -> plan review
    assert r["interrupt"]["type"] == "plan_review"
    assert s.resume("approve")["status"] == "done"


def test_reopen_after_failed_resume(monkeypatch):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    s = new_session()
    r = s.start({"role": "Data Analyst", "location": "Bangalore"}, review_plan=True)
    assert r["interrupt"]["type"] == "plan_review" and s.previous_kind() is None

    real_compute = nodes.stats.compute

    def boom(*a, **k):
        raise RuntimeError("unexpected failure")
    monkeypatch.setattr(nodes.stats, "compute", boom)
    with pytest.raises(RuntimeError):
        s.resume("approve")
    monkeypatch.setattr(nodes.stats, "compute", real_compute)
    assert s.reopen()["interrupt"]["type"] == "plan_review"
    assert s.resume("approve")["status"] == "done"


def test_paused_run_survives_restart_with_sqlite(monkeypatch, tmp_path):
    monkeypatch.setattr("scout.runner.persist_store", lambda s: None)
    from scout.graph import sqlite_checkpointer
    db = tmp_path / "cp.sqlite"
    store = InMemoryStore()
    s1 = Session(graph=build_graph(checkpointer=sqlite_checkpointer(db), store=store), store=store)
    r = s1.start({"role": "Engineer", "location": "Texas"}, review_plan=True)
    assert r["interrupt"]["type"] == "clarify"

    graph2 = build_graph(checkpointer=sqlite_checkpointer(db), store=store)     # a fresh process
    s2 = Session.restore(graph2, store, s1.thread_id)
    assert s2.history[-1]["result"]["interrupt"]["questions"] == r["interrupt"]["questions"]
    assert s2.resume(["Software engineer"])["interrupt"]["type"] == "plan_review"
    assert Session.restore(graph2, store, "no-such-run") is None
