"""MarketBrief -> readable Markdown."""

from __future__ import annotations

from .fx import fmt_rate
from .schemas import MarketBrief

BADGE = {"High": "🟢 High", "Medium": "🟡 Medium", "Low": "⚪ Low"}
OUTLOOK = {"Favourable": "🟢 Favourable", "Competitive": "🟠 Competitive", "Hard to fill": "🔴 Hard to fill"}


def _money(v: float, cur: str) -> str:
    return f"{cur} {v:,.0f}"


def to_markdown(b: MarketBrief) -> str:
    s, r, n = b.market_stats, b.recommendations, b.run_notes
    out = [f"# Talent Market Brief: {b.role}, {b.location}", ""]
    out += [f"**Hiring outlook: {OUTLOOK[b.hiring_outlook.label]}**: {b.hiring_outlook.reason}", ""]
    out += ["## Summary", b.summary, ""]

    out += ["## Insights", "", "| # | Insight | Confidence | Postings behind it |", "|---|---|---|---|"]
    for i, ins in enumerate(b.insights, 1):
        out.append(f"| {i} | {ins.text} | {BADGE[ins.confidence]} | {ins.n_postings} |")
    out.append("")

    out += ["## Recommendations", f"- **Job title:** {r.suggested_job_title} ({r.title_rationale})"]
    if r.salary_band:
        sb = r.salary_band
        out.append(f"- **Salary band ({sb.period}):** {_money(sb.low, sb.currency)} to {_money(sb.high, sb.currency)}, "
                   f"median {_money(sb.median, sb.currency)} (middle 50% of {sb.n_postings} postings with stated pay)")
    if r.salary_note:
        out.append(f"- **Pay note:** {r.salary_note}")
    out.append(f"- **Lead the job description with:** {', '.join(r.top_skills) or 'n/a (no skills extracted)'}")
    out.append("")

    out += ["## Market numbers", "| Metric | Value |", "|---|---|",
            f"| Relevant postings | {s.n_relevant} |",
            f"| Posted in last 7 / 30 days | {s.posted_last_7_days} / {s.posted_last_30_days} |",
            f"| Newest / oldest posting | {s.newest_posting or 'n/a'} / {s.oldest_posting or 'n/a'} |",
            f"| Distinct employers | {s.unique_employers} |",
            f"| Postings stating pay | {s.n_with_pay} ({round(s.pay_disclosure_share * 100)}%) |"]
    if s.salary_median is not None:
        out.append(f"| Median {s.period} pay | {_money(s.salary_median, s.currency)} |")
        out.append(f"| Middle 50% | {_money(s.salary_p25, s.currency)} to {_money(s.salary_p75, s.currency)} |")
    if s.fx_rate and s.salary_median_local is not None:
        out.append(f"| Median {s.period} pay in {s.source_currency} | {_money(s.salary_median_local, s.source_currency)} "
                   f"(middle 50% {_money(s.salary_p25_local, s.source_currency)} to {_money(s.salary_p75_local, s.source_currency)}) |")
    for lv in s.pay_by_seniority:
        out.append(f"| Median {s.period} pay, {lv['level']} | {_money(lv['median'], s.currency)} ({lv['n']} postings) |")
    if s.weekly_postings:
        out.append("| Postings per week, oldest to newest | " + ", ".join(str(w["count"]) for w in s.weekly_postings) + " |")
    if s.fx_rate:
        out.append(f"| Exchange rate | 1 {s.source_currency} = {fmt_rate(s.fx_rate)} {s.currency} (ECB, {s.fx_date}) |")
    out.append("")
    if s.top_employers:
        out += ["**Top hiring employers:** " + ", ".join(f"{e.name} ({e.count})" for e in s.top_employers), ""]
    if s.employers:
        out += ["## Who is hiring",
                f"{len(s.employers)} companies. Well-known companies are typed from a fixed list; the rest are judged by "
                "the model from the name and posting text.", ""]
        for t, label in (("product", "Product-based"), ("service", "Service-based"), ("other", "Other or unclear")):
            group = [e for e in s.employers if e.type == t]
            out.append(f"**{label}** ({len(group)} companies, {s.employer_mix.get(t, 0)} postings): "
                       + (", ".join(f"{e.name} ({e.count})" for e in group) or "none"))
            out.append("")
    if s.top_skills:
        out += [f"**Most-requested skills** (once per posting, {s.skills_analysed_postings} postings analysed): "
                + ", ".join(f"{k.name} ({k.count})" for k in s.top_skills), ""]

    out += ["## Run notes"]
    if n.questions_asked:
        out.append("**Questions asked:**")
        out += [f"- Q: {q.question}\n  - A: {q.answer}" for q in n.questions_asked]
    else:
        out.append("- No clarifying questions were needed.")
    if n.search_plan:
        p = n.search_plan
        out.append(f"- **Search plan:** titles {', '.join(p.title_variants)}; where '{p.where or p.country_code.upper()}' "
                   f"({p.country_code}); last {p.max_days_old} days; target {p.target_postings}.")
    out.append(f"- **Postings:** {n.postings_fetched} fetched, {n.postings_after_dedupe} after dedupe, "
               f"{s.n_relevant} relevant, {n.postings_analysed} analysed for skills. Broaden retries used: {n.retries_used}.")
    if n.search_queries:
        out.append("- **API calls:**")
        out += [f"  - {q}" for q in n.search_queries]
    if n.assumptions:
        out.append("- **Assumptions:**")
        out += [f"  - {a}" for a in n.assumptions]
    if n.errors:
        out.append("- **Errors handled:**")
        out += [f"  - {e}" for e in n.errors]
    out.append(f"- Source: {n.data_source}. Generated {n.generated_at}.")
    return "\n".join(out) + "\n"
