"""Clarity-check evaluation: does the agent pause exactly when it should?

Runs only the assess_clarity node (one LLM call per case) on evals/clarity_cases.json and
compares its pause decision, and the country it resolved, with the expected values. Run it after
any change to the clarity prompt or the deterministic guards:

    python -m evals.run_clarity            # all cases
    python -m evals.run_clarity --limit 5  # a quick subset

Each case costs one Gemini call, so mind the free-tier daily limit.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from scout import nodes

CASES = Path(__file__).with_name("clarity_cases.json")


def run(limit: int | None = None, delay: float = 4.0) -> int:
    cases = json.loads(CASES.read_text(encoding="utf-8"))[:limit]
    wrong, rows = [], []
    for i, c in enumerate(cases, 1):
        state = {"request": {"role": c["role"], "location": c["location"]}, "preferences": {}, "qa_log": [],
                 "clarify_rounds": 0}
        try:
            out = nodes.assess_clarity(state)["clarity"]
            paused, country = not out["is_clear"], out["normalized"]["country_code"]
            questions = out["questions"]
        except Exception as e:  # count a failed call as wrong, and say why
            paused, country, questions = None, None, [f"ERROR {type(e).__name__}: {str(e)[:80]}"]
        ok = paused == c["pause"] and (c["country"] is None or paused or country == c["country"])
        rows.append((ok, c, paused, country, questions))
        if not ok:
            wrong.append(c)
        print(f"{'PASS' if ok else 'FAIL'}  {c['role']} / {c['location']}: expected "
              f"{'pause' if c['pause'] else 'no pause'}, got {'pause' if paused else 'no pause' if paused is False else 'error'}"
              f" (country {country}){'  Q: ' + ' | '.join(questions) if paused or not ok else ''}", flush=True)
        if i < len(cases):
            time.sleep(delay)  # stay under the per-minute rate limit
    n = len(cases)
    print(f"\n{n - len(wrong)} of {n} correct ({round(100 * (n - len(wrong)) / n)}%).")
    should_pause = [r for r in rows if r[1]["pause"]]
    no_pause = [r for r in rows if not r[1]["pause"]]
    print(f"Paused when it should: {sum(r[0] for r in should_pause)} of {len(should_pause)}. "
          f"Ran straight through when it should: {sum(r[0] for r in no_pause)} of {len(no_pause)}.")
    return 0 if not wrong else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between calls")
    a = ap.parse_args()
    sys.exit(run(a.limit, a.delay))
