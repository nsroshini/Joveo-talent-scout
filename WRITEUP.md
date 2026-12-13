# Talent Market Scout Agent: write-up

## Architecture

The agent is a LangGraph `StateGraph` with 13 nodes over a typed `ScoutState` (see the diagram in the README).
The state holds the raw `request`, the model's `clarity` verdict and the `normalized` request, a `qa_log` of
questions and answers, the `plan`, the tool-call `messages`, `all_postings` (deduped across fetch attempts) and
`postings` (the relevant subset), `retry_count`, `batch_results` (an `operator.add` reducer that merges the
parallel `Send` workers), the computed `stats` and `facts`, `assumptions`, `errors` and the final `brief`.

The main design choice is to **compute numbers in code and have the model write the words**. The LLM does four
things: judge whether the request is clear, plan the search and call the Adzuna `@tool`, label each posting
(relevant or not, its skills, and whether its employer is a product or service company), and write the wording
of the brief. Every count, median, middle 50%, share, weekly trend, pay-by-seniority figure and confidence tag is
computed in `stats.py`. Each one becomes a numbered fact with the number of postings behind it. The brief writer
must cite a fact for each insight. If a sentence contains a number that isn't in its fact, the sentence is
replaced by the fact. This is how every number in a brief traces back to real postings.

Where a figure rests on a judgement rather than a count, its confidence is capped at Medium: company type
(model-labelled, with well-known companies fixed from a list), seniority (read from title words) and the weekly
trend (shaped by what the searches returned). Pay can be shown in any of the 13 currencies Adzuna reports in.
Each salary is converted at the ECB reference rate before the median is taken, and the rate is stated.

Both required decisions are conditional edges. `route_clarity` decides between clarifying and planning, and
`route_enough` decides between broadening the search (at most twice) and analysing. Analysis fans out to
batches of 40 postings with `Send`, so a run with more than 200 postings stays within context.

## Human-in-the-loop

**Pause 1: clarify.** `clarify` calls `interrupt()` with 1–3 questions. The UI or CLI resumes with
`Command(resume=answers)` on the same `thread_id`, and the checkpointer restores the state. The answers go into
`qa_log` and the graph returns to `assess_clarity`, so a vague answer ("not sure") is checked again. After 2
rounds the agent proceeds on the most common reading and records that in the run notes. No earlier step in that
node has side effects, so re-running it on resume is safe.

**Pause 2: approve the plan.** This pause is optional. The user can approve the plan, edit its fields, or give
free-text feedback, which sends it back to `plan_search`.

**Going back.** Every screen has a Back button. Resuming from an old checkpoint is not enough, because LangGraph
replays the answer saved there. `Session.back()` therefore forks the thread with `update_state` and re-enters
the earlier pause, so a new answer replaces the old one in state.

**Persistence.** The app uses a SQLite checkpointer and keeps the run id in the URL, so reloading the page reopens
a paused run or a finished brief. The Store keeps each user's pay period, currency and last country between
runs.

## Evaluation

`evals/clarity_cases.json` holds 24 requests with the expected decision: 12 that should run straight through and
12 that should pause (generic titles, bare US states, unsupported countries, ambiguous city names, "Remote").
`python -m evals.run_clarity` runs only the clarity node on each. The current result is 24 of 24. Most of
those calls ran on the lite model, because the main model's daily free quota was used up that day. The offline
test suite (27 tests) fakes the LLM and Adzuna and covers the graph's routing, both pauses, Back, restore after a
restart, the broaden loop, batching, currency conversion and the Streamlit page itself.

## Failure modes (honest)

- **The model is not a reliable gatekeeper on its own.** In live testing Gemini once treated "Engineer, Texas" as
  clear. Two deterministic guards now back it up: a bare generic title, or a bare US state, always triggers the
  pause. Subtler ambiguity is still up to the model.
- **Free-tier quotas are tight.** The main model (gemini-3.5-flash) allows 20 requests a day on the free tier,
  enough for 2–3 briefs. High-volume calls (batch analysis, tool calling) therefore go to the lite model, and an
  exhausted quota hands over to the fallback at once. Parallel batches can still hit the per-minute limit; they
  retry with backoff, and a batch that still fails is counted for volume and pay but not skills, which the run
  notes say.
- **Adjacent roles leak in.** On one run the planner searched for "Business Analyst" as a variant of "Data
  Analyst". Tightening both prompts fixed that sample, but a subtler case can still get through, because the final
  relevance check is a model judgement.
- **Skill counts are a lower bound.** Adzuna returns only about 500 characters of each description, so the agent
  never sees skills listed further down. In the Bangalore sample SQL appears in only 3 of 46 Data Analyst
  postings, which is clearly an undercount. The brief says so, but the ranking is still noisy.
- **Pay rests on small samples in some markets.** Only 9% of Bangalore postings state pay (4 of 46), so that
  salary band is tagged Low confidence: honest, but not very useful to a client.
- **Company type is a judgement.** Lesser-known companies are labelled from a name and a 500-character snippet,
  and staffing agencies count as service even though they hire for a client.
- **The outlook is based on demand only.** There is no data on how many candidates are available, so
  "Favourable" vs "Hard to fill" is inferred from volume, how recent the postings are and how many employers
  are hiring.
- **Runs vary.** Title variants and questions can differ between runs of the same request.

## What's next

1. Fetch full job descriptions for a sample of postings, or use a second source, so skill counts are real
   rather than lower bounds.
2. Add candidate-supply signals so the hiring outlook is evidence-based: for example, how long postings stay
   open, or repost frequency as a sign that a role is hard to fill.
3. Move preferences and checkpoints to a hosted database, because Streamlit Cloud's disk is wiped on restart.
4. Extend the evaluation set beyond the clarity decision: expected title variants, relevance labels and a
   small hand-checked set of company types.
5. Compare more than two locations at once, and save briefs so a comparison can span sessions.
