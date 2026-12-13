# Talent Market Scout Agent: write-up

## Architecture

The agent is a LangGraph `StateGraph` with 13 nodes over a typed `ScoutState` (see the diagram in the README).
The state holds the raw `request`, the model's `clarity` verdict and the `normalized` request, a `qa_log` of
questions and answers, the `plan`, the tool-call `messages`, `all_postings` (deduped across fetch attempts) and
`postings` (the relevant subset), `retry_count`, `batch_results` (an `operator.add` reducer that merges the
parallel `Send` workers), the computed `stats` and `facts`, `assumptions`, `errors` and the final `brief`.

The main design choice is to **compute numbers in code and have the model write the words**. The LLM does four
things: judge whether the request is clear, plan the search and call the Adzuna `@tool`, tag each posting as
relevant and extract its skills, and write the wording of the brief. Every count, median, middle 50%, share and
confidence tag is computed in `stats.py`. Each one becomes a numbered fact with the number of postings behind it.
The brief writer must cite a fact for each insight. If a sentence contains a number that isn't in its fact, the
sentence is replaced by the fact. This is how every number in a brief traces back to real postings.

Both required decisions are conditional edges. `route_clarity` decides between clarifying and planning, and
`route_enough` decides between broadening the search (at most twice) and analysing. Analysis fans out to
batches of 40 postings with `Send`, so a run with more than 200 postings stays within context.

## Human-in-the-loop

**Pause 1: clarify.** `clarify` calls `interrupt()` with 1–3 questions. The UI or CLI resumes with
`Command(resume=answers)` on the same `thread_id`, and the `MemorySaver` checkpointer restores the state. The
answers go into `qa_log` and the graph returns to `assess_clarity`, so a vague answer ("not sure") is checked
again. After 2 rounds the agent proceeds on the most common reading and records that in the run notes. No
earlier step in that node has side effects, so re-running it on resume is safe.

**Pause 2: approve the plan.** This pause is optional. The user can approve the plan, edit its fields, or give
free-text feedback, which sends it back to `plan_search`.

The Store keeps each user's pay period and last country between runs. It is saved to disk, so it survives
restarts.

## Failure modes (honest)

- **The model is not a reliable gatekeeper on its own.** In live testing Gemini once treated "Engineer, Texas" as
  clear and assumed software engineering. I added a deterministic guard: a bare generic title always triggers the
  pause. Ambiguity the guard doesn't cover is still up to the model. For example, it doesn't always ask whether
  "Texas" means the whole state or one city.
- **Adjacent roles leak in.** On one run the planner searched for "Business Analyst" as a variant of "Data
  Analyst". Tightening both prompts fixed that sample, but a subtler case can still get through, because the final
  relevance check is a model judgement.
- **Skill counts are a lower bound.** Adzuna returns only about 500 characters of each description, so the agent
  never sees skills listed further down. In one sample, SQL appeared in only 10% of Data Analyst postings, which
  is clearly an undercount. The brief says so, but the ranking is still noisy.
- **Pay rests on small samples in some markets.** Only 12% of Bangalore postings state pay, so that salary band
  rests on 6 postings. It is tagged Low confidence, which is honest but not very useful to a client.
- **The outlook is based on demand only.** There is no data on how many candidates are available, so
  "Favourable" vs "Hard to fill" is inferred from volume, how recent the postings are and how many employers
  are hiring.
- **Runs vary.** Title variants and questions can differ between runs of the same request.

## What's next

1. Fetch full job descriptions for a sample of postings, or use a second source, so skill counts are real
   rather than lower bounds.
2. Add candidate-supply signals so the hiring outlook is evidence-based: for example, how long postings stay
   open, or repost frequency as a sign that a role is hard to fill.
3. Replace `MemorySaver` with a SQLite or Postgres checkpointer, so a paused run survives a restart.
4. Create an evaluation set of about 30 requests with expected outcomes (should it pause? which titles?) and run
   it on every prompt change. Prompt fixes like the Business Analyst one should be tested, not spot-checked.
5. Add multiple locations per brief, for clients comparing markets (pay can already be converted to one currency).
