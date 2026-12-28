# Talent Market Scout

**A human-in-the-loop LangGraph agent that turns a hiring request into a market report built from
live job postings.**

Give it a role and a place ("Data Analyst, Bangalore"). It asks when the request is ambiguous,
lets you approve the search plan, and fetches current postings from the **Adzuna Jobs API**, widening
the search when there are too few. It then analyses them in parallel batches and writes a brief on
demand, pay (13 currencies), skills and employers as JSON, Markdown and PDF. Two briefs can be
compared side by side. Built with LangGraph, LangChain, Gemini and Streamlit.

[Sample reports](#samples) ·
[How it works](#how-it-works) ·
[Code vs model](#what-the-code-computes-and-what-the-model-writes) ·
[Setup](#setup) ·
[Evaluation](#evaluation) ·
[Limitations](#known-limitations) ·
[Write-up](WRITEUP.md)

## Example reports

Both were generated from live Adzuna data in December 2026. They describe the postings the search
returned, not the whole market.

| Request | What happened | Result |
|---|---|---|
| Data Analyst, Bangalore | Clear request, ran without a pause | 138 postings fetched, 46 relevant, 40 employers. Only 4 state pay, so the pay finding is marked Low confidence. [Report](samples/01_data_analyst_bangalore_clear/brief.md) · [PDF](samples/01_data_analyst_bangalore_clear/brief.pdf) |
| Engineer, Texas | Asked which kind of engineer and which part of Texas, then waited for plan approval | 156 relevant postings, 83 employers. Median stated pay USD 170,000 from 25 postings, Medium confidence. [Report](samples/02_engineer_texas_ambiguous/brief.md) · [PDF](samples/02_engineer_texas_ambiguous/brief.pdf) |

## What the code computes and what the model writes

| Part of the report | Source |
|---|---|
| Counts, medians, middle 50%, shares, weekly trend, confidence tags | **Python** (`scout/stats.py`), from the postings |
| Salary period and currency conversion | **Python** rules and European Central Bank reference rates |
| Whether a posting is relevant, its skills, its employer type | **Model** labels, one per posting. Python counts them; well-known employers come from a fixed list |
| Wording of the insights and summary | **Model**. If a number in the text is not in the computed facts, the text is replaced by the facts |
| Hiring outlook and its reason, suggested job title and its rationale | **Model** judgement from demand signals. These lines do not go through the number check |

The number check compares figures, not meaning: it stops an invented number, but it does not prove
that a sentence interprets a number correctly.

---

## How it works

```mermaid
graph TD;
  START([start]) --> load_preferences
  load_preferences --> assess_clarity
  assess_clarity -. clear .-> plan_search
  assess_clarity -. ambiguous .-> clarify["clarify ⏸ interrupt()"]
  clarify --> assess_clarity
  plan_search --> review_plan["review_plan ⏸ interrupt() (optional)"]
  review_plan -. feedback .-> plan_search
  review_plan -. approved .-> fetch_agent
  fetch_agent -. tool calls .-> tools["tools (ToolNode: search_jobs)"]
  fetch_agent -. no calls .-> collect
  tools --> collect
  collect -. too few, retries < 2 .-> broaden
  broaden --> fetch_agent
  collect -. "enough / retries used: Send() x N" .-> analyse_batch
  collect -. zero postings .-> merge_stats
  analyse_batch --> merge_stats
  merge_stats --> write_brief
  write_brief --> save_preferences
  save_preferences --> END([end])

  classDef human fill:#fde68a,stroke:#b45309,color:#1f2937
  classDef model fill:#dbeafe,stroke:#1d4ed8,color:#1f2937
  classDef code fill:#e5e7eb,stroke:#4b5563,color:#1f2937
  class clarify,review_plan human
  class assess_clarity,plan_search,fetch_agent,analyse_batch,write_brief model
  class load_preferences,tools,collect,broaden,merge_stats,save_preferences code
```

Yellow nodes wait for a person, blue nodes call the model, and grey nodes are plain Python.

| Node | What it does |
|---|---|
| `load_preferences` | Reads remembered preferences (pay period, currency, last country) from a LangGraph **Store** |
| `assess_clarity` | LLM → `ClarityCheck` (structured output): is the role/location specific? Normalises the request, lists 1–3 questions if not. Deterministic guards always ask when the role is a bare generic title ("Engineer", "Manager", "Analyst"...) or the location is a bare US state ("Texas") |
| `clarify` | **HITL pause #1**: `interrupt()` with the questions; resumed with `Command(resume=answers)`, then loops back to `assess_clarity` so a vague answer is re-checked (max 2 rounds, then proceeds on a stated assumption) |
| `plan_search` | LLM → `SearchPlan`: title variants, location, date range, target postings |
| `review_plan` | **HITL pause #2** (optional): approve, edit the plan fields, or give free-text feedback to re-plan |
| `fetch_agent` | Model with the `search_jobs` `@tool` bound decides which calls to make (titles, pages, radius, dates) |
| `tools` | LangGraph `ToolNode` executes the calls against Adzuna |
| `collect` | Dedupes (Adzuna id + title/company/location reposts) across attempts; first-pass relevance filter on title |
| `broaden` | Appends a broaden instruction; the model chooses how (adjacent titles, wider dates, wider region). At most 2 times |
| `analyse_batch` | Runs in parallel via **`Send`**: LLM → `BatchAnalysis` (relevance, canonical skills and employer type, product / service / other, per posting), 40 postings per batch. Python then gives each company its majority type and counts postings per type for the **Who is hiring** section, which lists every hiring company |
| `merge_stats` | Pure Python: salary normalisation and currency conversion, median and middle 50% (also in the local currency), pay by seniority, pay disclosure share, recency and postings per week, employers with name variants merged and product/service type, skill counts, evidence facts with confidence |
| `write_brief` | LLM → `BriefDraft` (wording, outlook, title); assembled with the computed numbers into a validated `MarketBrief` |
| `save_preferences` | Writes preferences back to the Store |

### Key design decisions

- **Numbers come from code, words from the model.** The LLM never computes a statistic. `stats.py`
  turns postings into numbered *facts* (e.g. `C2: Median annual pay is INR 900,000 ... from 41 postings`),
  each with the count behind it and a rule-based confidence. The model writes insights that cite a
  `fact_id`; any insight or summary containing a number that does not appear in its source fact is
  replaced by the fact itself (`numbers_are_traceable`). The check covers the insights and the summary. It allows
  a few counting words (1, 2, 3, 5, 50) and does not cover the outlook reason or the title rationale.
- **Both routing decisions are conditional edges** (`route_clarity`, `route_enough`), not logic hidden in a prompt.
- **The model judges ambiguity, but code backs it up where it matters.** In live testing Gemini once treated
  "Engineer, Texas" as clear and silently assumed software engineering. A bare generic title now always triggers
  the pause (`_is_generic_role` in `nodes.py`), and so does a bare US state ("Texas": whole state or one
  metro?, `_bare_us_state`). Subtler cases stay with the model.
- **Relevance is filtered twice:** a cheap title match against the plan's title variants, then the LLM's
  per-posting `relevant` flag, which removes adjacent jobs that share a word (Business Analyst for Data Analyst).
  The run notes report how many postings each step removed, so the counts add up.
- **The tool returns `content_and_artifact`.** The model sees a one-line summary per call (cheap on tokens);
  the full postings ride along as the `ToolMessage` artifact for the graph.
- **The analysis fan-out uses `Send`**, and an `operator.add` reducer on `batch_results` merges the results.
  Batching is always on (40 per call) because smaller batches give more reliable structured output;
  this also covers the "more than 200 postings" requirement.
- **Graceful degradation everywhere:** Adzuna 429/5xx/timeouts retry with exponential backoff (`tenacity`) and then
  return an error string to the model instead of raising; failed LLM calls fall back to a second Gemini model
  (`with_fallbacks`); a failed analysis batch is recorded and the run continues; a failed brief writer
  falls back to a template brief built from the facts.

### Confidence thresholds

| Tag | Rule | Why |
|---|---|---|
| High | ≥ 30 postings behind the finding | a median or share over 30+ points moves only a few % if one posting changes |
| Medium | 10–29 postings | directionally right, but one large employer can still skew it |
| Low | < 10 postings | anecdotal; directional only |

Salary confidence is also downgraded one level when the middle 50% spread exceeds 80% of the median
(the postings are probably describing different levels of job). A skill's confidence is capped by the
number of postings analysed.

### Salary handling
- Adzuna *predicted* salaries are excluded: they are a model estimate, not pay the employer disclosed.
- Value = midpoint of min/max. Period comes from text cues ("per hour", "per month", "LPA") or, failing that,
  from per-currency magnitude thresholds (INR 60,000 is monthly, USD 60,000 is annual), then annualised
  (hourly × 2080, daily × 260, monthly × 12). Every inference is listed in the run notes.
- Pay is reported in the postings' currency by default. If another currency is picked, each posting's annualised
  salary is converted at the latest ECB reference rate (Frankfurter API, free, no key, cached 24h) **before** the
  median and middle 50% are computed. The period is detected in the original currency first, and the run notes
  state the rate, its date and its source.

---

## Setup

Requires Python 3.10+.

```bash
git clone https://github.com/nsroshini/Joveo-talent-scout.git
cd Joveo-talent-scout
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then fill in the keys
```

Keys (both free, no card):
- **Adzuna**: https://developer.adzuna.com/signup → `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`
- **Gemini**: https://aistudio.google.com/apikey → `GOOGLE_API_KEY`

Models: `gemini-3.5-flash` for the clarity check, search plan and brief; `gemini-3.5-flash-lite` for the
high-volume calls (batch analysis, tool calling). Each falls back to the other. Override with `GEMINI_MODEL`,
`GEMINI_FALLBACK_MODEL` and `GEMINI_BULK_MODEL`. The free tier allows only 20 requests a day on
`gemini-3.5-flash`, so the split keeps that quota for the calls where quality shows most. New AI Studio keys can
no longer call the 2.5 models.

Adzuna quota: a run makes one call per title variant per page (typically 3–8 calls). Responses are cached
on disk for 24 hours (`data/adzuna_cache/`, `ADZUNA_CACHE_HOURS`), so repeating a search costs nothing.
`ADZUNA_MAX_PAGES` caps pages per search on a small quota.

Protecting the quota on a public deployment (set these in `.env` or Streamlit secrets):
- `ADZUNA_DAILY_CALL_CAP` (default 40): live Adzuna calls allowed per day across the app. Cached repeats don't count.
- `SEARCHES_PER_SESSION` (default 3): searches one browser session may start.
- `APP_ACCESS_CODE` (optional): entering it in the sidebar lifts the per-session limit.

The sidebar shows the searches left and today's live Adzuna calls.

## Run

**Web UI** (handles both pauses):
```bash
streamlit run app.py
```
Each screen has a **Back** button. Going back uses LangGraph time travel: `Session.back()` forks the thread from the
earlier pause's checkpoint (`update_state`) and re-enters that pause, so a new answer replaces the old one in state.
Your earlier answers are filled in, and re-entering a pause makes no LLM or Adzuna call.

Runs are checkpointed to SQLite (`data/checkpoints.sqlite`) and the run id is kept in the URL (`?run=...`), so
reloading the page reopens a paused run or a finished brief. After two or more briefs in a session, **Compare two
briefs** in the sidebar shows them side by side, with pay converted to the first brief's currency and period.
The footer shows a build id, so you can tell whether a deployment is running the latest code.

**CLI** (interactive):
```bash
python cli.py "Data Analyst" "Bangalore"
python cli.py "Engineer" "Texas" --review-plan
```

**CLI** (scripted answers, saves the outputs):
```bash
python cli.py "Engineer" "Texas" --answer "Software engineer" --answer "Whole state" --save samples/my_run
```
Options: `--seniority`, `--work-mode`, `--pay-period monthly`, `--currency USD`, `--user <id>`.

**Tests** (offline; the LLM and Adzuna are faked, so no keys or cost):
```bash
pytest -q
```
They cover the clarify interrupt/resume, plan review, Back, restoring a paused run after a restart, the
broaden-twice loop, Adzuna failure and the daily call cap, >200 postings batching, the number-traceability guard,
salary normalisation, currency conversion, company merging and typing, pay by seniority, the weekly trend, and
the Streamlit page itself (`tests/test_app.py` drives it headlessly).

## Evaluation

**Clarification routing** (live; one Gemini call per case):
```bash
python -m evals.run_clarity
```
This tests one decision: whether the agent should pause to ask a question or go straight on. There are
24 requests, 12 that should run through and 12 that should pause. The last recorded run routed 24 of 24
as expected, mostly on the lite model because the main model's daily quota was used up
([write-up](WRITEUP.md#evaluation)). The set is small, was written for this project, and its output is not
stored in the repository.

It does not measure the accuracy of the reports. Relevance labels, skill extraction, employer types and
the hiring outlook have not been evaluated against hand-checked data.

## Samples

`samples/` holds two runs, each with `brief.json`, `brief.md`, `brief.pdf` and `transcript.json` (the questions asked and answers given):
- `01_data_analyst_bangalore_clear/`: clear request, goes straight through (no pauses).
- `02_engineer_texas_ambiguous/`: triggers the clarifying pause ("Which kind of engineer?" and "All of Texas, or
  one metro area?"), then the plan-approval pause. Both were produced from live Adzuna data on 2026-12-12 and
  regenerated with the current code on 2026-12-13.

## Project layout
```
scout/
  graph.py     StateGraph wiring (nodes, conditional edges, checkpointer, store)
  state.py     typed state (ScoutState) and the Send payload
  nodes.py     node functions and routing functions
  tools.py     search_jobs @tool (content_and_artifact)
  adzuna.py    API client with retry/backoff, 24h cache, daily call cap and usage counter
  schemas.py   Pydantic models (LLM outputs and the final MarketBrief)
  stats.py     dedupe, relevance, statistics, facts, confidence, traceability check
  salary.py    salary period detection and annualisation
  skills.py    skill canonicalisation (Postgres → PostgreSQL)
  prompts.py   all prompts
  employers.py company name merging, known company types, type memory across runs
  fx.py        exchange rates (ECB via Frankfurter) for currency conversion
  llm.py       Gemini models, fallbacks and the main/bulk split
  render.py    Markdown rendering
  pdf.py       Markdown -> PDF
  runner.py    run/resume/back/restore helper + JSON-persisted Store
  version.py   code version (footer build id, redeploy detection)
app.py         Streamlit UI
ui.py          page styling and brief layout
cli.py         command-line runner
tests/         offline tests, including a headless test of the Streamlit page
evals/         clarity evaluation set and runner
```

## Known limitations
- **Adzuna descriptions are snippets (~500 characters)**, so skill extraction sees only part of each posting;
  skills listed lower down an ad are under-counted.
- **Coverage is limited to Adzuna's 19 countries.** Other locations prompt the user to pick a supported one.
- **The outlook is a judgment from demand-side signals** (volume, recency, employer count). There is no
  candidate-supply data, so "plenty of talent" is inferred, not measured.
- **Product vs service is a model judgement** from the company name and the ~500-character snippet. Staffing agencies count as
  service even though they hire for a client. The fact is capped at Medium confidence for this reason.
- **Period inference by magnitude can misclassify** unusual salaries (e.g. a very low annual salary read as monthly).
  The run notes say how many were inferred.
- **Currency conversion uses one daily reference rate.** It does not adjust for purchasing power or cost of living,
  so a converted figure shows what the pay is worth in another currency, not what an equivalent role pays there.
- **The first-pass relevance filter is title-based**, so an oddly titled relevant posting can be dropped before the LLM sees it.
- **Runs are not fully reproducible.** Even at temperature 0, Gemini can choose different title variants or
  ask different questions for the same request, so two runs of one request can differ by a few postings.
- **Small pay samples.** In India few postings state pay (9% for Data Analyst, Bangalore), so salary bands often
  rest on fewer than 10 postings; the brief marks them Low confidence.
- **One page per title by default.** For very common roles Adzuna reports thousands of matches, but the plan
  targets ~150 postings to keep the quota and LLM cost down; the brief describes the sample, not the whole market.
- **Saved state lives on the app's own disk.** Checkpoints (SQLite) and preferences (`data/preferences.json`)
  survive reloads and process restarts, but Streamlit Cloud wipes its disk when the app is rebuilt or woken from
  sleep, so there they last only as long as the container.
- **Seniority is read from title words** ("Junior", "Senior", "Lead"...); a title with no level counts as mid.
- **The per-session search limit can be reset by opening a new session**; the daily Adzuna call cap is the
  real guard.
