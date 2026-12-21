"""30-question evaluation benchmark, shared by the dashboard and scripts/run_eval.py.

What it measures (be precise about this in interviews):
- execution success: the final SQL ran without error. It does NOT check that the
  answer is correct; there are no gold queries yet.
- non-empty result: the SQL ran AND returned at least one row (a cheap sanity check).
- rescue rate: of the questions that needed more than one attempt, the share that
  ended in success (i.e. the self-correction loop saved them).
- attempts: generation + fix attempts used (max 3).
"""

from __future__ import annotations

import time

BENCHMARK = {
    "easy": [
        "How many customers are there in total?",
        "What is the average product price?",
        "How many orders have status 'completed'?",
        "List all product categories",
        "What is the total number of reviews?",
        "How many customers are in the gold tier?",
        "What is the most expensive product?",
        "How many products are in the Electronics category?",
        "What is the total revenue from all completed orders?",
        "How many orders were placed in total?",
    ],
    "medium": [
        "Which city has the most customers?",
        "What is the average order value by customer tier?",
        "Which product category has the most orders?",
        "Show the top 5 products by total quantity sold",
        "What percentage of orders were cancelled?",
        "Which customers placed more than 5 orders?",
        "What is the average rating per product category?",
        "How many new customers signed up each month this year?",
        "What is the revenue contribution of each category?",
        "Which tier has the highest average order value?",
    ],
    "hard": [
        "What is the 3-month rolling average revenue?",
        "Which customers have bought from more than 3 different categories?",
        "Find products that have never been ordered",
        "What is the repeat purchase rate by customer tier?",
        "Show the revenue rank of each product within its category",
        "Which customers spent more than the average customer spend?",
        "What is the day-of-week revenue breakdown?",
        "Find the top customer in each city by total spend",
        "What is the correlation between product price and average rating?",
        "Show cumulative revenue over time",
    ],
}


def _is_rate_limit(exc: Exception) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return "429" in text or "rate limit" in text or "ratelimit" in text


def run_benchmark(copilot, *, pause_s: float = 0.0, max_rate_limit_retries: int = 4, log=print) -> list[dict]:
    """Run every benchmark question once and return one result dict per question.

    API rate-limit errors are retried with backoff and never counted as model
    failures, so the score reflects the model and the correction loop only.
    """
    rows: list[dict] = []
    total = sum(len(v) for v in BENCHMARK.values())
    i = 0
    for difficulty, questions in BENCHMARK.items():
        for q in questions:
            i += 1
            result = None
            for retry in range(max_rate_limit_retries + 1):
                try:
                    result = copilot.run(q)
                    break
                except Exception as exc:  # noqa: BLE001
                    if _is_rate_limit(exc) and retry < max_rate_limit_retries:
                        wait = 20 * (retry + 1)
                        log(f"  rate-limited, waiting {wait}s")
                        time.sleep(wait)
                        continue
                    result = {"error": f"{type(exc).__name__}: {exc}", "attempts": 0,
                              "row_count": 0, "sql": ""}
                    break
            ok = result["error"] is None
            rows.append({
                "difficulty": difficulty,
                "question": q,
                "success": ok,
                "non_empty": ok and result.get("row_count", 0) > 0,
                "attempts": result.get("attempts", 0),
                "rows": result.get("row_count", 0),
                "sql": result.get("sql", ""),
                "error": result["error"] or "",
            })
            log(f"[{i:2d}/{total}] {difficulty:6s} {'OK  ' if ok else 'FAIL'} "
                f"attempts={rows[-1]['attempts']} {q}")
            if pause_s:
                time.sleep(pause_s)
    return rows


def summarise(rows: list[dict]) -> dict:
    n = len(rows)
    ok = sum(r["success"] for r in rows)
    multi = [r for r in rows if r["attempts"] > 1]
    rescued = sum(r["success"] for r in multi)
    attempts = sum(r["attempts"] for r in rows)
    by_tier = {}
    for tier in BENCHMARK:
        tr = [r for r in rows if r["difficulty"] == tier]
        by_tier[tier] = {"success": sum(r["success"] for r in tr), "total": len(tr)}
    return {
        "n_questions": n,
        "execution_success": ok,
        "execution_success_pct": round(100 * ok / n, 1) if n else 0.0,
        "non_empty_results": sum(r["non_empty"] for r in rows),
        "needed_retry": len(multi),
        "rescued": rescued,
        "rescue_rate_pct": round(100 * rescued / len(multi), 1) if multi else None,
        "total_attempts": attempts,
        "avg_attempts": round(attempts / n, 2) if n else 0.0,
        "by_tier": by_tier,
    }
