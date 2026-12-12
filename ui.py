"""Styling and HTML building blocks for the Streamlit app.

Visual language: deep indigo-to-pink gradient header, light lavender surfaces, navy headings,
rounded cards with thin borders, coloured chips for confidence and hiring outlook.
Every piece of model or posting text is HTML-escaped before it is placed in markup.
"""

from __future__ import annotations

from html import escape

import streamlit as st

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

/* steps */
.ts-steps { display: flex; gap: 8px; margin: 0 0 22px; flex-wrap: wrap; }
.ts-step { flex: 1; min-width: 140px; border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px;
  font: 500 .85rem 'Inter'; color: var(--muted); background: #fff; }
.ts-step b { display: block; font: 600 .7rem 'Inter'; letter-spacing: .1em; text-transform: uppercase; color: #9A9CB5; }
.ts-step.done { background: var(--lav); }
.ts-step.done b { color: var(--indigo); }
.ts-step.now { border-color: var(--indigo); box-shadow: 0 0 0 2px rgba(75,79,201,.15); color: var(--navy); }
.ts-step.now b { color: var(--indigo); }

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
.ts-row span:first-child { color: var(--muted); }
.ts-row { gap: 12px; }
.ts-row span:last-child { color: var(--navy); font-weight: 600; text-align: right; white-space: nowrap; font-size: .86rem; }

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


STEPS = ["Request", "Clarify", "Plan", "Brief"]


def steps(current: int) -> None:
    """current: index into STEPS of the active step (len(STEPS) = all done)."""
    parts = []
    for i, name in enumerate(STEPS):
        cls = "done" if i < current else "now" if i == current else ""
        parts.append(f'<div class="ts-step {cls}"><b>Step {i + 1}</b>{name}</div>')
    html(f'<div class="ts-steps">{"".join(parts)}</div>')


def welcome() -> None:
    cards = [
        ("Step 1 · Ask", "It asks when it's unclear",
         "Vague requests like “Engineer, Texas” pause for 1–3 targeted questions before any search runs."),
        ("Step 2 · Search", "Live postings, your approval",
         "You approve or edit the search plan; the agent then calls the Adzuna jobs API and dedupes results."),
        ("Step 3 · Brief", "Every number traceable",
         "Demand, pay and skills are computed from the postings, with a confidence tag and posting count on each insight."),
    ]
    html('<div class="ts-grid c3">' + "".join(
        f'<div class="ts-card lav"><div class="ts-label">{a}</div><h4>{b}</h4><p>{c}</p></div>' for a, b, c in cards)
        + "</div>")
    html('<div class="ts-card"><div class="ts-label">Get started</div>'
         '<p>Pick a <b>role</b> and <b>location</b> in the panel on the left and press <b>Research market</b>. '
         'Try <b>Engineer</b> in <b>Texas, USA</b> to see the agent pause and ask.</p></div>')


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

    section("Evidence", "Market numbers")
    rows = [("Relevant postings", f'{s["n_relevant"]:,}'),
            ("Posted in last 7 / 30 days", f'{s["posted_last_7_days"]} / {s["posted_last_30_days"]}'),
            ("Newest / oldest posting", f'{s.get("newest_posting") or "n/a"} / {s.get("oldest_posting") or "n/a"}'),
            ("Postings stating pay", f'{s["n_with_pay"]} ({share}%)')]
    if s.get("salary_median") is not None:
        rows.append((f'Middle 50% ({s["period"]})', f'{_money(s["salary_p25"], s["currency"])} – {_money(s["salary_p75"], s["currency"])}'))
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
