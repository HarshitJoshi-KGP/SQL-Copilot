# 🧠 SQL Analytics Co-pilot

Natural language → SQL → Results → Chart → Explanation → Follow-ups

## Features
- **Schema-aware SQL generation** — injects table names, columns, sample rows into context
- **Self-correction loop** — validates SQL before running, auto-fixes errors (up to 3 retries)
- **Auto chart selection** — picks bar/line/pie/scatter based on result shape
- **Plain English explanation** — LLM explains what the query found in simple terms  
- **Follow-up suggestions** — suggests 3 next questions based on result
- **Query caching** — same question returns instantly
- **30-query eval benchmark** — measures execution accuracy + self-correction rescue rate
- **CSV upload support** — works on any data, not just demo DB
- **Free** — uses Groq API (GPT-OSS 120B), no cost

## Quickstart
```bash
pip install -r requirements.txt

# Seed demo e-commerce database
python data/seed_db.py

# Run dashboard
streamlit run dashboard/app.py
```

Get a free Groq API key at: https://console.groq.com

## Database
Demo: E-commerce DB with customers, products, orders, order_items, reviews (200 customers, 775 orders)

Or upload your own:
- CSV file → auto-converted to SQLite table
- SQLite .db file → used directly

## Benchmark

30 questions (10 easy, 10 medium, 10 hard) in `core/benchmark.py`. Run:

```bash
python scripts/run_eval.py
```

Results are saved to `results/eval_results.csv` (per question) and `results/eval_summary.json`.

- **Execution success**: the final SQL ran without error. This does not check that the answer is correct; there are no gold queries yet.
- **Rescue rate**: of the questions that needed a retry, the share the self-correction loop saved.
- **Average attempts**: generation plus fix attempts per question (maximum 3).

**Latest results** (`openai/gpt-oss-120b` via Groq, 21 Dec 2026):

| Metric | Result |
|---|---|
| Execution success | 30/30 (easy 10/10, medium 10/10, hard 10/10) |
| Correct on manual review | 29/30 ([`results/manual_review.csv`](results/manual_review.csv)) |
| Average attempts | 1.03 (1 question needed a retry and was fixed) |

The one incorrect answer, the 3-month rolling average, ran without error but averaged single orders instead of monthly revenue. Execution success alone would have missed it; adding gold queries with result-set comparison is the next step.

## Resume Bullet
> Built Text2SQL co-pilot with LLM-powered self-correction loop; validator catches
> schema errors before execution; benchmarked on a 30-query eval set across single-table, join, and window function queries.
