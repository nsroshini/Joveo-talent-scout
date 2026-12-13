from datetime import datetime, timezone

from scout import salary, skills, stats


def test_skill_variants_merge_and_count_once():
    assert skills.canonical_set(["Postgres", "PostgreSQL", "postgres", "SQL"]) == {"PostgreSQL", "SQL"}
    assert skills.canonical("MS Excel") == "Excel"
    assert skills.canonical("dbt") == "Dbt" or skills.canonical("dbt") == "dbt"


def test_salary_period_detection():
    assert salary.detect_period("£15 per hour", 15, "GBP") == ("hourly", "text")
    assert salary.detect_period("", 45, "USD") == ("hourly", "magnitude")
    assert salary.detect_period("", 6000, "USD") == ("monthly", "magnitude")
    assert salary.detect_period("", 90000, "USD") == ("annual", "magnitude")
    assert salary.detect_period("", 60000, "INR") == ("monthly", "magnitude")
    assert salary.detect_period("", 900000, "INR") == ("annual", "magnitude")


def test_predicted_salary_excluded_and_hourly_annualised():
    assert salary.annual_salary({"salary_min": 50000, "salary_is_predicted": True}, "USD") is None
    assert salary.annual_salary({"salary_min": None, "salary_max": None}, "USD") is None
    s = salary.annual_salary({"salary_min": 20, "salary_max": 30, "salary_is_predicted": False}, "USD")
    assert s["annual"] == 25 * 2080


def test_summarise_quartiles():
    out = salary.summarise([10, 20, 30, 40, 50])
    assert out == {"median": 30, "p25": 20, "p75": 40}
    assert salary.summarise([]) == {"median": None, "p25": None, "p75": None}


def test_dedupe_and_title_match():
    ps = [
        {"id": "1", "title": "Data Analyst", "company": "A", "location": "X"},
        {"id": "1", "title": "Data Analyst", "company": "A", "location": "X"},
        {"id": "2", "title": "Data Analyst ", "company": "a", "location": "x"},  # repost
        {"id": "3", "title": "Data Engineer", "company": "B", "location": "X"},
    ]
    assert [p["id"] for p in stats.dedupe(ps)] == ["1", "3"]
    assert stats.title_matches("Senior Data Analyst", ["Data Analyst"])
    assert not stats.title_matches("Data Engineer", ["Data Analyst"])


def test_confidence_thresholds():
    assert stats.confidence_for(30) == "High"
    assert stats.confidence_for(29) == "Medium"
    assert stats.confidence_for(10) == "Medium"
    assert stats.confidence_for(9) == "Low"


def test_compute_and_traceability():
    now = datetime(2026, 12, 12, tzinfo=timezone.utc)
    postings = [
        {"id": str(i), "title": "Data Analyst", "company": f"C{i % 3}", "location": "Bangalore",
         "created": "2026-12-10T00:00:00Z", "salary_min": 600000 + i * 10000, "salary_max": 800000 + i * 10000,
         "salary_is_predicted": i % 2 == 0, "description": ""}
        for i in range(12)
    ]
    batches = [{"postings": [{"posting_id": str(i), "relevant": i != 11, "skills": ["SQL", "Postgres", "postgresql"]}
                             for i in range(12)]}]
    s, facts, _ = stats.compute(postings, batches, "INR", "annual", "Data Analyst", "Bangalore", 30, now=now)
    assert s["n_relevant"] == 11
    assert s["n_with_pay"] == 5          # odd ids 1..9 are employer-stated
    assert s["top_skills"][0]["count"] == 11
    assert {x["name"] for x in s["top_skills"]} == {"SQL", "PostgreSQL"}
    ids = {f["id"] for f in facts}
    assert {"D1", "C1", "C2", "S1"} <= ids
    d1 = next(f for f in facts if f["id"] == "D1")
    assert stats.numbers_are_traceable("There are 11 open roles.", [d1["statement"]])
    assert not stats.numbers_are_traceable("There are 400 open roles.", [d1["statement"]])


def test_pay_converted_per_posting_before_median():
    now = datetime(2026, 12, 12, tzinfo=timezone.utc)
    postings = [{"id": str(i), "title": "Data Analyst", "company": "C", "location": "Bangalore",
                 "created": "2026-12-10T00:00:00Z", "salary_min": v, "salary_max": v, "salary_is_predicted": False,
                 "description": ""} for i, v in enumerate([600000, 900000, 1200000])]
    fx = {"source": "INR", "target": "USD", "rate": 0.01, "date": "2026-12-11", "origin": "test"}
    local, _, _ = stats.compute(postings, [], "INR", "annual", "Data Analyst", "Bangalore", 30, now=now)
    usd, facts, _ = stats.compute(postings, [], "INR", "annual", "Data Analyst", "Bangalore", 30, now=now, fx=fx)
    assert local["currency"] == "INR" and local["fx_rate"] is None
    assert usd["currency"] == "USD" and usd["source_currency"] == "INR"
    assert usd["salary_median"] == local["salary_median"] * 0.01 == 9000
    c2 = next(f for f in facts if f["id"] == "C2")
    assert "USD 9,000" in c2["statement"] and "converted from INR" in c2["statement"]


def test_employer_type_majority_and_mix():
    now = datetime(2026, 12, 12, tzinfo=timezone.utc)
    rows = [("Acme", "product"), ("Acme", "product"), ("Acme", "service"), ("TCS", "service"), ("Mystery", "other"),
            ("Unknown", "product")]
    postings = [{"id": str(i), "title": "Data Analyst", "company": c, "location": "X", "created": "2026-12-10T00:00:00Z",
                 "description": ""} for i, (c, _) in enumerate(rows)]
    batches = [{"postings": [{"posting_id": str(i), "relevant": True, "skills": [], "employer_type": t}
                             for i, (_, t) in enumerate(rows)]}]
    s, facts, _ = stats.compute(postings, batches, "INR", "annual", "Data Analyst", "X", 30, now=now)
    types = {e["name"]: e["type"] for e in s["employers"]}
    assert types == {"Acme": "product", "TCS": "service", "Mystery": "other"}   # "Unknown" is not listed
    assert s["employer_mix"] == {"product": 3, "service": 1, "other": 2}         # Unknown company counts as other
    d4 = next(f for f in facts if f["id"] == "D4")
    assert d4["confidence"] == "Low" and "3 of 6 postings (50%) are from product companies" in d4["statement"]
    assert stats.employer_type_from_votes(__import__("collections").Counter(product=1, service=1)) == "product"


def _post(i, company="C", title="Data Analyst", pay=None, created="2026-12-10T00:00:00Z"):
    return {"id": str(i), "title": title, "company": company, "location": "X", "created": created,
            "salary_min": pay, "salary_max": pay, "salary_is_predicted": False, "description": ""}


NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)


def test_company_variants_merge_and_known_types_win():
    from scout.employers import company_key
    assert company_key("Judge Group, Inc.") == company_key("Judge Group") == "judge group"
    assert company_key("Accenture India Pvt Ltd") == "accenture"
    posts = [_post(0, "Infosys Ltd"), _post(1, "Infosys Limited"), _post(2, "Infosys Ltd"), _post(3, "Newco")]
    batches = [{"postings": [{"posting_id": str(i), "relevant": True, "skills": [], "employer_type": "product"}
                             for i in range(4)]}]
    s, _, notes = stats.compute(posts, batches, "INR", "annual", "Data Analyst", "X", 30, now=NOW)
    assert s["unique_employers"] == 2
    assert s["employers"][0] == {"name": "Infosys Ltd", "count": 3, "type": "service"}   # known list beats the model
    assert any("variants" in a for a in notes) and any(True for _ in notes)


def test_memory_labels_unanalysed_employers():
    s, _, _ = stats.compute([_post(0, "Oldco")], [], "INR", "annual", "Data Analyst", "X", 30, now=NOW,
                            type_memory={"oldco": "product"})
    assert s["employers"][0]["type"] == "product"


def test_seniority_pay_local_pay_and_weekly_trend():
    titles = ["Junior Data Analyst"] * 3 + ["Data Analyst"] * 3 + ["Senior Data Analyst"] * 3
    pays = [500000, 600000, 700000, 900000, 1000000, 1100000, 1500000, 1600000, 1700000]
    created = ["2026-12-10T00:00:00Z"] * 5 + ["2026-11-30T00:00:00Z"] * 4
    posts = [_post(i, "C", t, p, c) for i, (t, p, c) in enumerate(zip(titles, pays, created))]
    fx = {"source": "INR", "target": "USD", "rate": 0.01, "date": "d", "origin": "t"}
    s, facts, _ = stats.compute(posts, [], "INR", "annual", "Data Analyst", "X", 30, now=NOW, fx=fx)
    assert [(lv["level"], lv["n"], lv["median"]) for lv in s["pay_by_seniority"]] == \
        [("junior", 3, 6000), ("mid", 3, 10000), ("senior", 3, 16000)]
    assert s["salary_median_local"] == 1000000 and s["salary_median"] == 10000
    assert [w["count"] for w in s["weekly_postings"]] == [0, 0, 4, 5]          # 30 days -> 4 full weeks, oldest first
    ids = {f["id"] for f in facts}
    assert {"C3", "D5"} <= ids


def test_adzuna_daily_cap_blocks_live_calls_but_not_cache(monkeypatch, tmp_path):
    import pytest
    from scout import adzuna
    monkeypatch.setattr(adzuna, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(adzuna, "USAGE_FILE", tmp_path / "usage.json")
    monkeypatch.setattr(adzuna.config, "ADZUNA_APP_ID", "x")
    monkeypatch.setattr(adzuna.config, "ADZUNA_APP_KEY", "y")
    monkeypatch.setattr(adzuna.config, "ADZUNA_DAILY_CALL_CAP", 1)
    monkeypatch.setattr(adzuna, "_get", lambda url, params: {"count": 0, "results": []})
    adzuna.search_page("a", "", "us")                      # live call 1 of 1
    adzuna.search_page("a", "", "us")                      # same search: served from cache, still fine
    with pytest.raises(adzuna.AdzunaError, match="daily limit"):
        adzuna.search_page("b", "", "us")                  # a new live call is refused
    assert adzuna.calls_today() == 1 and adzuna.usage()["total"] == 1
