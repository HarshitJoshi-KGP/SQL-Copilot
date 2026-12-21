"""Run the 30-question benchmark from the command line and save the results.

Usage (from the repo root):
    pip install -r requirements.txt
    python data/seed_db.py                      # only if data/ecommerce.db is missing
    export GROQ_API_KEY=...                     # or put it in .env
    python scripts/run_eval.py

Writes:
    results/eval_results.csv   one row per question (tier, success, attempts, SQL, error)
    results/eval_summary.json  headline numbers, written as exact fractions

Explanations and follow-up suggestions are switched off during the eval: they
don't affect whether the SQL runs, and leaving them on triples the API calls,
which hits Groq's free-tier rate limits.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.benchmark import run_benchmark, summarise  # noqa: E402
from core.copilot import GROQ_MODEL, SQLCopilot  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "ecommerce.db"))
    ap.add_argument("--pause", type=float, default=6.0,
                    help="seconds between questions (keeps under free-tier rate limits)")
    ap.add_argument("--out", default=str(ROOT / "results"))
    args = ap.parse_args()

    copilot = SQLCopilot(args.db)
    # Eval mode: skip the non-SQL LLM calls (see module docstring).
    copilot._explain = lambda *a, **k: ""
    copilot._suggest_followups = lambda *a, **k: []

    rows = run_benchmark(copilot, pause_s=args.pause)
    s = summarise(rows)
    s.update({"model": GROQ_MODEL, "run_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")})

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "eval_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "eval_summary.json").write_text(json.dumps(s, indent=2))

    n = s["n_questions"]
    print("\n=== Summary ===")
    print(f"Execution success: {s['execution_success']}/{n} ({s['execution_success_pct']}%)")
    print(f"Non-empty results: {s['non_empty_results']}/{n}")
    if s["needed_retry"]:
        print(f"Self-correction rescue: {s['rescued']}/{s['needed_retry']} ({s['rescue_rate_pct']}%)")
    else:
        print("Self-correction rescue: no question needed a retry")
    print(f"Average attempts: {s['total_attempts']}/{n} = {s['avg_attempts']}")
    for tier, v in s["by_tier"].items():
        print(f"  {tier:6s} {v['success']}/{v['total']}")
    print(f"\nSaved to {out}/eval_results.csv and eval_summary.json")


if __name__ == "__main__":
    main()
