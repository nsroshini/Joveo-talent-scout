"""Deterministic analysis: dedupe, relevance filter, market stats and evidence facts.

Every number in the final brief is produced here from the postings, never by the LLM.
The LLM only extracts skills per posting and writes the wording around these facts.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Optional

from . import config, salary, skills

SENIORITY_WORDS = {
    "senior", "sr", "junior", "jr", "lead", "principal", "staff", "head", "chief", "associate",
    "entry", "level", "graduate", "intern", "trainee", "mid", "i", "ii", "iii", "iv",
}
STOP_WORDS = {"and", "or", "of", "the", "a", "an", "in", "for", "to", "with", "&", "-", "/"}


# --------------------------------------------------------------------------- helpers
def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", (text or "").lower()).strip()


def _tokens(text: str) -> set[str]:
    return {t for t in _norm(text).split() if t not in STOP_WORDS and t not in SENIORITY_WORDS}


def _parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def top(counter: Counter, k: int) -> list[dict]:
    """Most common first; ties broken alphabetically so output is reproducible."""
    return [{"name": n, "count": c} for n, c in sorted(counter.items(), key=lambda x: (-x[1], x[0].lower()))[:k]]


def fmt_money(value: float, currency: str) -> str:
    step = 1000 if value >= 100_000 else 100
    return f"{currency} {round(value / step) * step:,.0f}"


def fmt_pct(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%" if whole else "0%"


# --------------------------------------------------------------------------- fetch stage
def dedupe(postings: list[dict]) -> list[dict]:
    """Drop exact duplicates (same Adzuna id) and reposts (same title + company + location)."""
    seen_ids, seen_keys, out = set(), set(), []
    for p in postings:
        key = (_norm(p.get("title")), _norm(p.get("company")), _norm(p.get("location")))
        if p.get("id") in seen_ids or key in seen_keys:
            continue
        seen_ids.add(p.get("id"))
        seen_keys.add(key)
        out.append(p)
    return out


def title_matches(title: str, variants: list[str]) -> bool:
    """Cheap first-pass relevance: the posting title contains every core word of some variant.

    'Senior Data Analyst' matches variant 'Data Analyst'; 'Data Engineer' does not.
    The LLM does a second, smarter relevance pass during analysis.
    """
    t = _tokens(title)
    return any(v_tokens and v_tokens <= t for v_tokens in (_tokens(v) for v in variants))


# --------------------------------------------------------------------------- confidence
LEVELS = ["Low", "Medium", "High"]


def confidence_for(n: int) -> str:
    if n >= config.CONF_HIGH_N:
        return "High"
    if n >= config.CONF_MEDIUM_N:
        return "Medium"
    return "Low"


def _min_conf(*levels: str) -> str:
    return min(levels, key=LEVELS.index)


def _downgrade(level: str) -> str:
    return LEVELS[max(0, LEVELS.index(level) - 1)]


# --------------------------------------------------------------------------- analysis stage
def compute(
    postings: list[dict],
    batch_results: list[dict],
    currency: str,
    period: str,
    role: str,
    location: str,
    max_days_old: int,
    now: Optional[datetime] = None,
    fx: Optional[dict] = None,
) -> tuple[dict, list[dict], list[str]]:
    """Return (MarketStats dict, facts, assumptions).

    `currency` is the currency postings use; period detection works in it. If `fx` (from
    fx.conversion) is given, each posting's annual pay is converted before medians are taken."""
    now = now or datetime.now(timezone.utc)
    assumptions: list[str] = []

    analysis = {}
    for br in batch_results:
        for item in br.get("postings", []):
            analysis[str(item["posting_id"])] = item

    relevant = [p for p in postings if analysis.get(p["id"], {}).get("relevant", True)]
    dropped = len(postings) - len(relevant)
    if dropped:
        assumptions.append(f"{dropped} title-matched postings were judged off-target by the model and excluded.")
    n = len(relevant)

    # ---- demand & volume
    dates = [d for d in (_parse_date(p.get("created")) for p in relevant) if d]
    last7 = sum(1 for d in dates if (now - d).days < 7)
    last30 = sum(1 for d in dates if (now - d).days <= 30)  # Adzuna max_days_old=30 is inclusive
    employers = Counter(p["company"] for p in relevant if p.get("company") and p["company"] != "Unknown")
    titles = Counter(p["title"] for p in relevant)

    # ---- compensation
    pays, inferred = [], Counter()
    for p in relevant:
        s = salary.annual_salary(p, currency)
        if s:
            pays.append(s["annual"])
            if s["basis"] == "magnitude" and s["period_found"] != "annual":
                inferred[s["period_found"]] += 1
    for per, cnt in inferred.items():
        assumptions.append(f"{cnt} salaries had no stated period and were treated as {per} based on their size, then annualised.")
    if pays and any(p.get("salary_is_predicted") for p in relevant):
        assumptions.append("Salaries estimated by Adzuna (not stated by the employer) were excluded from pay figures.")
    divisor = 12 if period == "monthly" else 1
    rate = fx["rate"] if fx else 1.0
    pay = salary.summarise([v * rate / divisor for v in pays])

    # ---- skills (counted once per posting)
    skill_counts: Counter = Counter()
    analysed = 0
    for p in relevant:
        a = analysis.get(p["id"])
        if a is None:
            continue
        analysed += 1
        skill_counts.update(skills.canonical_set(a.get("skills", [])))

    # ---- who is hiring: each employer gets the type most of its analysed postings were given
    votes: dict[str, Counter] = {}
    for p in relevant:
        a = analysis.get(p["id"])
        if a and p.get("company") and p["company"] != "Unknown":
            votes.setdefault(p["company"], Counter())[a.get("employer_type") or "other"] += 1
    employer_type = {c: employer_type_from_votes(v) for c, v in votes.items()}
    all_employers = [{"name": e["name"], "count": e["count"], "type": employer_type.get(e["name"], "other")}
                     for e in top(employers, len(employers))]
    mix = Counter({"product": 0, "service": 0, "other": 0})
    for p in relevant:
        mix[employer_type.get(p.get("company"), "other")] += 1

    stats = {
        "n_relevant": n,
        "n_with_pay": len(pays),
        "pay_disclosure_share": round(len(pays) / n, 3) if n else 0.0,
        "currency": fx["target"] if fx else currency,
        "source_currency": currency,
        "fx_rate": fx["rate"] if fx else None,
        "fx_date": fx["date"] if fx else None,
        "period": period,
        "salary_median": pay["median"],
        "salary_p25": pay["p25"],
        "salary_p75": pay["p75"],
        "posted_last_7_days": last7,
        "posted_last_30_days": last30,
        "newest_posting": max(dates).date().isoformat() if dates else None,
        "oldest_posting": min(dates).date().isoformat() if dates else None,
        "unique_employers": len(employers),
        "top_employers": top(employers, 5),
        "employers": all_employers,
        "employer_mix": dict(mix),
        "employers_classified": len(employer_type),
        "top_skills": top(skill_counts, 10),
        "top_titles": top(titles, 5),
        "skills_analysed_postings": analysed,
    }
    return stats, build_facts(stats, role, location, max_days_old), assumptions


TYPE_ORDER = ["product", "service", "other"]


def employer_type_from_votes(votes: Counter) -> str:
    """Majority label across an employer's postings; ties go to product, then service."""
    return max(TYPE_ORDER, key=lambda t: (votes.get(t, 0), -TYPE_ORDER.index(t)))


def build_facts(s: dict, role: str, location: str, max_days_old: int) -> list[dict]:
    """Numbered evidence statements. Each has the n behind it and a rule-based confidence."""
    facts: list[dict] = []
    n = s["n_relevant"]
    where = location or "the selected country"

    def add(fid, dim, statement, n_behind, conf, why):
        facts.append({"id": fid, "dimension": dim, "statement": statement, "n": n_behind,
                      "confidence": conf, "confidence_reason": why})

    if n == 0:
        add("D1", "demand", f"No relevant postings for {role} in {where} were found in the last {max_days_old} days.",
            0, "Low", "no postings")
        return facts

    add("D1", "demand", f"{n} relevant {role} postings in {where} from the last {max_days_old} days.",
        n, confidence_for(n), f"{n} postings")
    add("D2", "demand",
        f"{s['posted_last_7_days']} of {n} postings ({fmt_pct(s['posted_last_7_days'], n)}) were posted in the last 7 days.",
        n, confidence_for(n), f"share over {n} postings")
    if s["top_employers"]:
        top = ", ".join(f"{e['name']} ({e['count']})" for e in s["top_employers"][:3])
        top5 = sum(e["count"] for e in s["top_employers"])
        add("D3", "demand",
            f"{s['unique_employers']} distinct employers are hiring; the top 5 account for {top5} of {n} postings ({fmt_pct(top5, n)}). Most active: {top}.",
            n, confidence_for(n), f"{n} postings")

    if s.get("employers_classified"):
        mix, by_type = s["employer_mix"], Counter(e["type"] for e in s["employers"])
        conf = _min_conf(confidence_for(n), "Medium")
        add("D4", "demand",
            f"{mix['product']} of {n} postings ({fmt_pct(mix['product'], n)}) are from product companies "
            f"({by_type['product']} employers) and {mix['service']} ({fmt_pct(mix['service'], n)}) from service "
            f"companies such as IT services, consulting and staffing firms ({by_type['service']} employers); "
            f"{mix['other']} ({fmt_pct(mix['other'], n)}) are from other or unclear employers.",
            n, conf, f"{n} postings; company type is judged by the model from the name and posting text, so capped at Medium")

    k = s["n_with_pay"]
    add("C1", "compensation", f"{k} of {n} postings ({fmt_pct(k, n)}) state a salary.",
        n, confidence_for(n), f"share over {n} postings")
    if k and s["salary_median"] is not None:
        cur, per = s["currency"], s["period"]
        converted = f", converted from {s['source_currency']}" if s.get("fx_rate") else ""
        conf = confidence_for(k)
        why = f"{k} postings with stated pay"
        spread = (s["salary_p75"] - s["salary_p25"]) / s["salary_median"] if s["salary_median"] else 0
        if k >= 4 and spread > config.SALARY_SPREAD_DOWNGRADE:
            conf = _downgrade(conf)
            why += f"; wide spread (middle 50% is {round(spread * 100)}% of median) so downgraded"
        add("C2", "compensation",
            f"Median {per} pay is {fmt_money(s['salary_median'], cur)}; the middle 50% earn "
            f"{fmt_money(s['salary_p25'], cur)} to {fmt_money(s['salary_p75'], cur)} (from {k} postings with stated pay{converted}).",
            k, conf, why)

    m = s["skills_analysed_postings"]
    for i, sk in enumerate(s["top_skills"][:6], start=1):
        c = sk["count"]
        add(f"S{i}", "skills",
            f"{sk['name']} is requested in {c} of {m} analysed postings ({fmt_pct(c, m)}).",
            c, _min_conf(confidence_for(c), confidence_for(m)), f"{c} mentions across {m} analysed postings")
    return facts


# --------------------------------------------------------------------------- traceability check
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return {m.replace(",", "") for m in _NUM.findall(text or "")}


def numbers_are_traceable(text: str, sources: list[str]) -> bool:
    """True if every number in `text` appears in one of the source statements."""
    allowed = set().union(*(numbers_in(s) for s in sources)) if sources else set()
    allowed |= {"1", "2", "3", "5", "50"}  # harmless counting words like "top 5", "middle 50%"
    return numbers_in(text) <= allowed
