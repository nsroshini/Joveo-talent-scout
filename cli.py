"""Command-line runner.

Interactive:
    python cli.py "Data Analyst" "Bangalore"
    python cli.py "Engineer" "Texas" --review-plan

Scripted (for reproducible sample runs): answers are used in order at each pause.
    python cli.py "Engineer" "Texas" --answer "Software engineer" --answer "Whole state" --save samples/x
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scout.pdf import to_pdf
from scout.runner import Session


def ask(prompt: str, scripted: list[str]) -> str:
    if scripted:
        value = scripted.pop(0)
        print(f"{prompt}{value}   [scripted]")
        return value
    return input(prompt)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    ap =argparse.ArgumentParser(description="Talent Market Scout Agent")
    ap.add_argument("role")
    ap.add_argument("location")
    ap.add_argument("--seniority")
    ap.add_argument("--work-mode", choices=["onsite", "remote", "hybrid", "any"])
    ap.add_argument("--currency", type=str.upper, help="show pay in this currency, e.g. USD (default: the postings' own)")
    ap.add_argument("--pay-period", choices=["annual", "monthly"])
    ap.add_argument("--user", default="default", help="user id for remembered preferences")
    ap.add_argument("--review-plan", action="store_true", help="pause to approve/edit the search plan")
    ap.add_argument("--answer", action="append", default=[], help="scripted answer for the next pause")
    ap.add_argument("--save", help="folder to write brief.json, brief.md and transcript.json")
    args = ap.parse_args()

    request = {"role": args.role, "location": args.location, "seniority": args.seniority,
               "work_mode": args.work_mode, "currency": args.currency, "pay_period": args.pay_period,
               "user_id": args.user}
    request = {k: v for k, v in request.items() if v}

    session = Session()
    transcript = {"request": request, "pauses": []}
    print(f"\n> Researching: {args.role}, {args.location}\n")
    result = session.start(request, review_plan=args.review_plan)

    while result["status"] == "paused":
        intr = result["interrupt"]
        if intr["type"] == "clarify":
            print(f"\nThe agent needs a bit more detail ({intr.get('reason', '')}):")
            answers = [ask(f"  {i}. {q}\n     > ", args.answer) for i, q in enumerate(intr["questions"], 1)]
            transcript["pauses"].append({"type": "clarify", "questions": intr["questions"], "answers": answers})
            result = session.resume(answers)
        else:  # plan_review
            print("\nProposed search plan:\n" + json.dumps(intr["plan"], indent=2))
            reply = ask("Press Enter to approve, or describe a change > ", args.answer)
            transcript["pauses"].append({"type": "plan_review", "plan": intr["plan"], "reply": reply or "approve"})
            result = session.resume(reply)

    print("\n" + result["markdown"])
    if args.save:
        out = Path(args.save)
        out.mkdir(parents=True, exist_ok=True)
        (out / "brief.json").write_text(json.dumps(result["brief"], indent=2, ensure_ascii=False), encoding="utf-8")
        (out / "brief.md").write_text(result["markdown"], encoding="utf-8")
        (out / "brief.pdf").write_bytes(to_pdf(result["markdown"]))
        (out / "transcript.json").write_text(json.dumps(transcript, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Saved to {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
