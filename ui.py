"""Styling and HTML building blocks for the Streamlit app.

Visual language: deep indigo-to-pink gradient header, light lavender surfaces, navy headings,
rounded cards with thin borders, coloured chips for confidence and hiring outlook.
Every piece of model or posting text is HTML-escaped before it is placed in markup.
"""

from __future__ import annotations

from html import escape

import streamlit as st

from scout.fx import fmt_rate

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');

:root {
  --navy: #1B1650; --indigo: #4B4FC9; --violet: #6E56CF; --pink: #B4589F;
  --lav: #F5F5FC; --lav2: #ECECF8; --line: #E3E3F0; --muted: #5B5F7A;
}
html, body, [class*="css"], .stMarkdown, .stTextInput, .stSelectbox { font-family: 'Inter', sans-serif; }
h1, h2, h3, h4, .ts-title, .ts-h { font-family: 'Poppins', sans-serif !important; color: var(--navy); }
.block-container { padding-top: 1.6rem; max-width: 1180px; }
[data-testid="InputInstructions"] { display: none; }
#MainMenu, footer { visibility: hidden; }

/* sidebar */
section[data-testid="stSidebar"] { background: var(--lav); border-right: 1px solid var(--line); }
section[data-testid="stSidebar"] .stForm { border: none; padding: 0; }
section[data-testid="stSidebar"] label p { font-weight: 600; color: var(--navy); font-size: .86rem; }
.ts-side-eyebrow { font: 600 .72rem 'Inter'; letter-spacing: .12em; color: var(--indigo); text-transform: uppercase; margin: .2rem 0 .1rem; }
.ts-side-title { font: 700 1.25rem 'Poppins'; color: var(--navy); margin-bottom: .6rem; }

/* buttons */
.stButton button, [data-testid="stFormSubmitButton"] button, .stDownloadButton button {
  border-radius: 10px; font-weight: 600; padding: .55rem 1.1rem; }
[data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"], .stButton button[kind="primary"] {
  background: linear-gradient(120deg, var(--indigo), var(--violet)); border: none; width: 100%; }

/* hero */
.ts-hero { background: linear-gradient(120deg, #2B2672 0%, #4B4FC9 55%, #B4589F 100%);
  border-radius: 16px; padding: 30px 34px; color: #fff; margin-bottom: 22px; }
.ts-eyebrow { font: 600 .75rem 'Inter'; letter-spacing: .14em; text-transform: uppercase; opacity: .85; }
.ts-hero .ts-title { color: #fff !important; font-size: 2.05rem; font-weight: 700; margin: 6px 0 8px; line-height: 1.2; }
.ts-hero p { margin: 0; max-width: 760px; opacity: .92; font-size: 1.02rem; line-height: 1.55; }

/* cards */
.ts-card { border: 1px solid var(--line); border-radius: 14px; padding: 18px 20px; background: #fff; height: 100%; }
.ts-card.lav { background: var(--lav); }
.ts-label { font: 600 .72rem 'Inter'; letter-spacing: .12em; text-transform: uppercase; color: var(--indigo); margin-bottom: 6px; }
.ts-card h4 { margin: 0 0 6px; font-size: 1.05rem; }
.ts-card p { margin: 0; color: var(--muted); font-size: .92rem; line-height: 1.5; }
.ts-grid { display: grid; gap: 14px; margin-bottom: 18px; }
.ts-grid.c3 { grid-template-columns: repeat(3, 1fr); }
.ts-grid.c4 { grid-template-columns: repeat(4, 1fr); }
.ts-grid.c2 { grid-template-columns: repeat(2, 1fr); }
@media (max-width: 900px) { .ts-grid.c3, .ts-grid.c4, .ts-grid.c2 { grid-template-columns: 1fr 1fr; } }

/* KPI */
.ts-kpi .v { font: 700 1.6rem 'Poppins'; color: var(--navy); line-height: 1.1; }
.ts-kpi .s { font-size: .82rem; color: var(--muted); margin-top: 4px; }

/* section heading */
.ts-h { font-size: 1.25rem; font-weight: 600; margin: 26px 0 12px; }
.ts-sec-eyebrow { font: 600 .72rem 'Inter'; letter-spacing: .14em; text-transform: uppercase; color: var(--indigo); margin-top: 26px; }
.ts-sec-eyebrow + .ts-h { margin-top: 2px; }

/* chips */
.ts-chip { display: inline-block; border-radius: 6px; padding: 3px 10px; font: 600 .78rem 'Inter'; border: 1px solid; white-space: nowrap; }
.ts-chip.High, .ts-chip.Favourable { background: #EAF6EE; color: #1E7B3C; border-color: #BFE3CB; }
.ts-chip.Medium, .ts-chip.Competitive { background: #FFF5E5; color: #A15C00; border-color: #F6D9A8; }
.ts-chip.Low { background: #F1F1F6; color: #55586F; border-color: #DADAE6; }
.ts-chip.Hard { background: #FDECEC; color: #B42318; border-color: #F5C2BE; }
.ts-skill { display: inline-block; background: var(--lav2); color: var(--navy); border-radius: 999px;
  padding: 5px 12px; margin: 0 6px 8px 0; font: 500 .85rem 'Inter'; }
.ts-skill i { font-style: normal; color: var(--indigo); font-weight: 600; margin-left: 4px; }

/* outlook */
.ts-outlook { display: flex; gap: 16px; align-items: center; border-radius: 14px; padding: 16px 20px; margin-bottom: 18px;
  border: 1px solid var(--line); background: var(--lav); }
.ts-outlook .ts-chip { font-size: .95rem; padding: 6px 14px; }
.ts-outlook p { margin: 0; color: var(--navy); }

/* insights */
.ts-ins { display: flex; gap: 14px; align-items: flex-start; border: 1px solid var(--line); border-radius: 12px;
  padding: 14px 16px; margin-bottom: 10px; background: #fff; }
.ts-ins .n { font: 700 .9rem 'Poppins'; color: var(--indigo); background: var(--lav2); border-radius: 8px;
  min-width: 30px; height: 30px; display: flex; align-items: center; justify-content: center; }
.ts-ins .t { flex: 1; color: var(--navy); line-height: 1.5; }
.ts-ins .m { text-align: right; font-size: .78rem; color: var(--muted); min-width: 120px; }
.ts-ins .m .ts-chip { margin-bottom: 4px; }

/* table-ish rows */
.ts-row { display: flex; justify-content: space-between; padding: 7px 0; border-bottom: 1px dashed var(--line); font-size: .92rem; }
.ts-row:last-child { border-bottom: none; }
.ts-bars { display: flex; align-items: flex-end; gap: 10px; height: 130px; margin: 10px 0 6px; }
.ts-bars .col { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; }
.ts-bars .b { width: 100%; background: linear-gradient(180deg, #6C5CE7, var(--indigo)); border-radius: 6px 6px 0 0; min-height: 2px; }
.ts-bars .c { font: 600 .8rem 'Inter'; color: var(--navy); margin-bottom: 4px; }
.ts-bars .l { font-size: .72rem; color: var(--muted); margin-top: 5px; }
.ts-quota { font-size: .78rem; color: var(--muted); background: #fff; border: 1px solid var(--line);
  border-radius: 10px; padding: 8px 10px; margin: 10px 0; line-height: 1.45; }
.ts-scroll { max-height: 330px; overflow-y: auto; padding-right: 6px; }
.ts-mix { display: flex; height: 10px; border-radius: 999px; overflow: hidden; background: var(--lav2); margin: 4px 0 16px; }
.ts-mix .product { background: var(--indigo); } .ts-mix .service { background: #E0459B; } .ts-mix .other { background: #C9C6DD; }
.ts-dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; }
.ts-dot.product { background: var(--indigo); } .ts-dot.service { background: #E0459B; } .ts-dot.other { background: #C9C6DD; }
.ts-row span:first-child { color: var(--muted); }
.ts-row { gap: 12px; }
.ts-row span:last-child { color: var(--navy); font-weight: 600; text-align: right; white-space: nowrap; font-size: .86rem; }

/* welcome */
.ts-intro { font: 600 .72rem 'Inter'; letter-spacing: .14em; text-transform: uppercase; color: var(--indigo); margin: 4px 0 12px; }
.ts-card h4 { margin-top: 2px; }
.ts-cta { border: 1px solid var(--line); border-left: 4px solid var(--indigo); border-radius: 12px; padding: 16px 20px; background: var(--lav); }
.ts-cta b { color: var(--navy); }
.ts-cta p { margin: 4px 0 0; color: var(--muted); font-size: .93rem; line-height: 1.5; }
.ts-footer { margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--line); color: #8A8DA6; font-size: .8rem; text-align: center; }

/* pause panel */
.ts-pause { border: 1px solid #F6D9A8; background: #FFFAF0; border-radius: 14px; padding: 16px 20px; margin-bottom: 14px; }
.ts-pause .ts-label { color: #A15C00; }
.ts-pause p { margin: 0; color: var(--navy); }
</style>
"""

def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)

def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)

def hero() -> None:
    html('<div class="ts-hero"><div class="ts-eyebrow">Talent intelligence · Live job postings</div>'
         '<div class="ts-title">Talent Market Scout</div>'
         '<p>Turn a hiring request into an evidence-backed market brief: how many jobs are open, what they pay, '
         'which skills employers want, and how hard the role will be to fill.</p></div>')

def welcome() -> None:
    cards = [
        ("Demand", "How many roles are open",
         "Relevant postings, how fresh they are, and which employers are hiring the most."),
        ("Compensation", "What the market pays",
         "Median and middle-50% pay from employer-stated salaries, normalised to one currency and period."),
        ("Skills", "What employers ask for",
         "The most-requested skills, counted once per posting, to lead the job description with."),
    ]
    html('<div class="ts-intro">Every brief covers</div><div class="ts-grid c3">' + "".join(
        f'<div class="ts-card"><div class="ts-label">{a}</div><h4>{b}</h4><p>{c}</p></div>'
        for a, b, c in cards) + "</div>")
    html('<div class="ts-cta"><div><b>Start a brief</b><p>Choose a role and location on the left, then select '
         '<b>Research market</b>. Ambiguous requests such as <b>Engineer</b> in <b>Texas, USA</b> prompt a short '
         'clarifying question first.</p></div></div>')

def footer(version: str = "") -> None:
    ver = f" · Build {escape(version)}" if version else ""
    html('<div class="ts-footer">Data from the Adzuna Jobs API · Figures are computed from live postings, '
         f'each insight shows the postings behind it{ver}</div>')

def pause_panel(label: str, text: str) -> None:
    html(f'<div class="ts-pause"><div class="ts-label">⏸ {escape(label)}</div><p>{escape(text)}</p></div>')

def _money(v, cur: str) -> str:
    return "n/a" if v is None else f"{cur} {v:,.0f}"

def _chip(label: str) -> str:
    cls = "Hard" if label == "Hard to fill" else label
    return f'<span class="ts-chip {escape(cls)}">{escape(label)}</span>'

def section(eyebrow: str, title: str) -> None:
    html(f'<div class="ts-sec-eyebrow">{escape(eyebrow)}</div><div class="ts-h">{escape(title)}</div>')

def brief(b: dict) -> None:
    s, r, o, n = b["market_stats"], b["recommendations"], b["hiring_outlook"], b["run_notes"]

    html(f'<div class="ts-sec-eyebrow">Talent market brief</div>'
         f'<div class="ts-h" style="font-size:1.7rem;margin-bottom:14px">{escape(b["role"])} · {escape(b["location"])}</div>')
    html(f'<div class="ts-outlook">{_chip(o["label"])}<p><b>Hiring outlook.</b> {escape(o["reason"])}</p></div>')

    pay = (f'{_money(s["salary_median"], s["currency"])}' if s.get("salary_median") is not None else "Not enough data")
    pay_sub = (f'median {s["period"]} pay · {s["n_with_pay"]} postings' if s.get("salary_median") is not None
               else "too few postings state pay")
    if s.get("fx_rate") and s.get("salary_median_local") is not None:
        pay_sub += f' · {_money(s["salary_median_local"], s["source_currency"])} locally'
    share = round(s["pay_disclosure_share"] * 100)
    kpis = [
        ("Relevant postings", f'{s["n_relevant"]:,}', f'last {n["search_plan"]["max_days_old"] if n.get("search_plan") else 30} days'),
        ("Posted this week", f'{s["posted_last_7_days"]:,}', f'of {s["n_relevant"]:,} in the last 7 days'),
        ("Hiring employers", f'{s["unique_employers"]:,}', "distinct companies"),
        ("Median pay", pay, pay_sub),
    ]
    html('<div class="ts-grid c4">' + "".join(
        f'<div class="ts-card ts-kpi"><div class="ts-label">{a}</div><div class="v">{escape(v)}</div><div class="s">{escape(sub)}</div></div>'
        for a, v, sub in kpis) + "</div>")
    html(f'<div class="ts-card lav"><div class="ts-label">Summary</div><p style="color:var(--navy);font-size:1rem">'
         f'{escape(b["summary"])}</p><p style="margin-top:8px;font-size:.82rem">{share}% of postings state pay.</p></div>')

    section("What the postings say", "Insights")
    html("".join(
        f'<div class="ts-ins"><div class="n">{i}</div><div class="t">{escape(ins["text"])}</div>'
        f'<div class="m">{_chip(ins["confidence"])}<br>{ins["n_postings"]} postings</div></div>'
        for i, ins in enumerate(b["insights"], 1)))

    section("For the job ad", "Recommendations")
    band = r.get("salary_band")
    band_html = (f'<div class="v" style="font:700 1.25rem Poppins;color:var(--navy)">{_money(band["low"], band["currency"])} – '
                 f'{_money(band["high"], band["currency"])}</div><p>median {_money(band["median"], band["currency"])} · '
                 f'middle 50% of {band["n_postings"]} postings with stated pay ({escape(band["period"])})</p>'
                 if band else "<p>Not enough postings state pay to suggest a band.</p>")
    if r.get("salary_note"):
        band_html += f'<p style="margin-top:6px;font-size:.82rem">{escape(r["salary_note"])}</p>'
    skills = "".join(f'<span class="ts-skill">{escape(k)}</span>' for k in r["top_skills"]) or "<p>No skills extracted.</p>"
    html('<div class="ts-grid c3">'
         f'<div class="ts-card"><div class="ts-label">Job title</div><h4>{escape(r["suggested_job_title"])}</h4>'
         f'<p>{escape(r["title_rationale"])}</p></div>'
         f'<div class="ts-card"><div class="ts-label">Salary band</div>{band_html}</div>'
         f'<div class="ts-card"><div class="ts-label">Lead the JD with</div>{skills}</div></div>')

    employers_section(s)

    section("Evidence", "Market numbers")
    rows = [("Relevant postings", f'{s["n_relevant"]:,}'),
            ("Posted in last 7 / 30 days", f'{s["posted_last_7_days"]} / {s["posted_last_30_days"]}'),
            ("Newest / oldest posting", f'{s.get("newest_posting") or "n/a"} / {s.get("oldest_posting") or "n/a"}'),
            ("Postings stating pay", f'{s["n_with_pay"]} ({share}%)')]
    if s.get("salary_median") is not None:
        rows.append((f'Middle 50% ({s["period"]})', f'{_money(s["salary_p25"], s["currency"])} – {_money(s["salary_p75"], s["currency"])}'))
    if s.get("fx_rate") and s.get("salary_p25_local") is not None:
        rows.append((f'Middle 50% in {s["source_currency"]}',
                     f'{_money(s["salary_p25_local"], s["source_currency"])} – {_money(s["salary_p75_local"], s["source_currency"])}'))
    if s.get("fx_rate"):
        rows.append(("Exchange rate", f'1 {s["source_currency"]} = {fmt_rate(s["fx_rate"])} {s["currency"]} ({s["fx_date"]})'))
    emp = "".join(f'<div class="ts-row"><span>{escape(e["name"])}</span><span>{e["count"]}</span></div>'
                  for e in s["top_employers"]) or "<p>n/a</p>"
    sk = "".join(f'<span class="ts-skill">{escape(k["name"])}<i>{k["count"]}</i></span>' for k in s["top_skills"]) or "<p>n/a</p>"
    html('<div class="ts-grid c3">'
         '<div class="ts-card"><div class="ts-label">Volume &amp; pay</div>'
         + "".join(f'<div class="ts-row"><span>{a}</span><span>{escape(v)}</span></div>' for a, v in rows) + "</div>"
         f'<div class="ts-card"><div class="ts-label">Top hiring employers</div>{emp}</div>'
         f'<div class="ts-card"><div class="ts-label">Most-requested skills</div>{sk}'
         f'<p style="font-size:.8rem;margin-top:4px">Counted once per posting, {s["skills_analysed_postings"]} postings analysed.</p></div>'
         "</div>")
    trend_and_levels(s)


def _week_label(weeks_ago: int) -> str:
    return "this week" if weeks_ago == 0 else f"{weeks_ago}w ago"


def trend_and_levels(s: dict) -> None:
    """Postings per week (bar chart) and median pay by seniority."""
    weekly = s.get("weekly_postings") or []
    cards = []
    if len(weekly) >= 2:
        top_count = max(w["count"] for w in weekly) or 1
        cols = "".join(
            f'<div class="col"><div class="c">{w["count"]}</div><div class="b" style="height:{70 * w["count"] / top_count:.0f}%"></div>'
            f'<div class="l">{_week_label(w["weeks_ago"])}</div></div>' for w in weekly)
        cards.append('<div class="ts-card"><div class="ts-label">Postings per week</div><div class="ts-bars">' + cols +
                     '</div><p style="font-size:.78rem">Relevant postings by posting date. Counts reflect what the '
                     'searches returned, so read the shape rather than the totals.</p></div>')
    levels = s.get("pay_by_seniority") or []
    if levels:
        rows = "".join(f'<div class="ts-row"><span>{lv["level"].title()} · {lv["n"]} postings</span>'
                       f'<span>{_money(lv["median"], s["currency"])}</span></div>' for lv in levels)
        cards.append(f'<div class="ts-card"><div class="ts-label">Median {escape(s["period"])} pay by seniority</div>{rows}'
                     '<p style="font-size:.78rem;margin-top:6px">Level is read from the job title (Junior, Senior, Lead…); '
                     'titles with no level count as mid. Levels with fewer than 3 stated salaries are left out.</p></div>')
    if cards:
        html('<div class="ts-grid c2">' + "".join(cards) + "</div>")


EMPLOYER_GROUPS = [
    ("product", "Product-based", "Build and sell their own products or platforms"),
    ("service", "Service-based", "IT services, consulting, outsourcing and staffing firms"),
    ("other", "Other or unclear", "Public sector, healthcare, education, or not enough to tell"),
]


def employers_section(s: dict, key: str = "emp") -> None:
    """Every hiring employer, split into product-based, service-based and other, with search and sort."""
    employers, mix, n = s.get("employers") or [], s.get("employer_mix") or {}, s["n_relevant"]
    if not employers:
        return
    section("Who is hiring", f"All {len(employers)} hiring companies")
    if n:
        bar = "".join(f'<div class="{t}" style="width:{100 * mix.get(t, 0) / n:.2f}%"></div>' for t, _, _ in EMPLOYER_GROUPS)
        legend = " &nbsp; ".join(f'<span class="ts-dot {t}"></span>{label} {mix.get(t, 0)} postings '
                                 f'({round(100 * mix.get(t, 0) / n)}%)' for t, label, _ in EMPLOYER_GROUPS)
        html(f'<p style="font-size:.88rem;color:var(--navy);margin:0">{legend}</p><div class="ts-mix">{bar}</div>')
    c1, c2 = st.columns([3, 1])
    query = c1.text_input("Find a company", key=f"{key}_q", placeholder="Type part of a company name",
                          label_visibility="collapsed").strip().lower()
    order = c2.selectbox("Sort", ["Most postings", "A to Z"], key=f"{key}_sort", label_visibility="collapsed")
    shown = [e for e in employers if query in e["name"].lower()]
    if order == "A to Z":
        shown = sorted(shown, key=lambda e: e["name"].lower())
    cards = []
    for t, label, desc in EMPLOYER_GROUPS:
        group = [e for e in shown if e["type"] == t]
        total = sum(1 for e in employers if e["type"] == t)
        count = f"{len(group)} of {total}" if query else f"{total}"
        rows = "".join(f'<div class="ts-row"><span>{escape(e["name"])}</span><span>{e["count"]}</span></div>'
                       for e in group) or ("<p>No match.</p>" if query else "<p>None found.</p>")
        cards.append(f'<div class="ts-card"><div class="ts-label"><span class="ts-dot {t}"></span>{label} · '
                     f'{count} companies</div><p style="font-size:.8rem;margin-bottom:6px">{desc}</p>'
                     f'<div class="ts-scroll">{rows}</div></div>')
    html('<div class="ts-grid c3" style="margin-bottom:8px">' + "".join(cards) + "</div>"
         '<p style="font-size:.8rem;margin:0 0 18px">Well-known companies are typed from a fixed list; the rest are '
         'judged by the model from the company name and posting text, so treat those as a guide. Name variants '
         '(Ltd, Inc., a country suffix) are merged. Numbers are relevant postings per company.</p>')


# ------------------------------------------------------------------ compare two briefs
def _pay_in(s: dict, currency: str, period: str) -> tuple[dict | None, str]:
    """Median and middle 50% of brief stats `s` in `currency` per `period`, plus a note on any conversion."""
    if s.get("salary_median") is None:
        return None, ""
    factor, notes = 1.0, []
    if s["currency"] != currency:
        from scout.fx import conversion
        conv = conversion(s["currency"], currency)
        factor *= conv["rate"]
        notes.append(f'1 {s["currency"]} = {fmt_rate(conv["rate"])} {currency} ({conv["date"]})')
    if s["period"] != period:
        factor *= 12 if period == "annual" else 1 / 12
        notes.append(f'{s["period"]} figures {"× 12" if period == "annual" else "÷ 12"}')
    vals = {k: s[f"salary_{k}"] * factor for k in ("median", "p25", "p75")}
    return vals, "; ".join(notes)


def compare(a: dict, b: dict) -> None:
    """Two finished briefs side by side; pay in the first brief's currency and period."""
    sa, sb = a["market_stats"], b["market_stats"]
    cur, per = sa["currency"], sa["period"]
    pa, _ = _pay_in(sa, cur, per)
    try:
        pb, note = _pay_in(sb, cur, per)
    except Exception:
        pb, note = None, "could not convert pay"

    def share(s, t):
        n = s["n_relevant"]
        return f'{round(100 * (s.get("employer_mix") or {}).get(t, 0) / n)}%' if n and s.get("employer_mix") else "n/a"

    def pay(p):
        return "Not enough data" if not p else _money(p["median"], cur)

    def band(p):
        return "n/a" if not p else f'{_money(p["p25"], cur)} – {_money(p["p75"], cur)}'

    rows = [
        ("Hiring outlook", a["hiring_outlook"]["label"], b["hiring_outlook"]["label"]),
        ("Relevant postings", f'{sa["n_relevant"]:,}', f'{sb["n_relevant"]:,}'),
        ("Posted in the last 7 days", f'{sa["posted_last_7_days"]:,}', f'{sb["posted_last_7_days"]:,}'),
        ("Hiring employers", f'{sa["unique_employers"]:,}', f'{sb["unique_employers"]:,}'),
        ("Product-based share of postings", share(sa, "product"), share(sb, "product")),
        ("Service-based share of postings", share(sa, "service"), share(sb, "service")),
        ("Postings stating pay", f'{round(100 * sa["pay_disclosure_share"])}%', f'{round(100 * sb["pay_disclosure_share"])}%'),
        (f"Median {per} pay ({cur})", pay(pa), pay(pb)),
        (f"Middle 50% ({cur})", band(pa), band(pb)),
        ("Top skills", ", ".join(k["name"] for k in sa["top_skills"][:5]) or "n/a",
         ", ".join(k["name"] for k in sb["top_skills"][:5]) or "n/a"),
    ]
    head = (f'<div class="ts-row" style="font-weight:700"><span style="flex:1.2"></span>'
            f'<span style="flex:1;text-align:left;color:var(--indigo)">{escape(a["role"])} · {escape(a["location"])}</span>'
            f'<span style="flex:1;text-align:left;color:var(--indigo)">{escape(b["role"])} · {escape(b["location"])}</span></div>')
    body = "".join(f'<div class="ts-row"><span style="flex:1.2">{escape(k)}</span>'
                   f'<span style="flex:1;text-align:left;white-space:normal">{escape(x)}</span>'
                   f'<span style="flex:1;text-align:left;white-space:normal">{escape(y)}</span></div>' for k, x, y in rows)
    foot = (f'<p style="font-size:.8rem;margin-top:8px">Pay for the second brief converted to match the first: {escape(note)}.</p>'
            if note else "")
    html(f'<div class="ts-card">{head}{body}{foot}</div>')
