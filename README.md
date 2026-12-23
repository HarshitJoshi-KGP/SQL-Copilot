# SQL Analytics Co-pilot

[![tests](https://github.com/HarshitJoshi-KGP/SQL-Copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/HarshitJoshi-KGP/SQL-Copilot/actions/workflows/tests.yml)
[![Live demo](https://img.shields.io/badge/demo-Streamlit-ff4b4b.svg)](https://3kyfse8rgm9kpjhmqsnimd.streamlit.app/)

Ask a question in plain English and get the SQL, the result, a chart and a short explanation. Works on
the demo shop database, or on your own CSV or SQLite file.

## Results

30 questions, 10 each of easy, medium and hard, including joins and window functions
(`openai/gpt-oss-120b` on Groq, 21 December 2026).

| Measure | Result |
|---|---|
| **Correct, checked by hand** | **29 of 30** ([review](results/manual_review.csv)) |
| Ran without error | 30 of 30 |
| Needed a second attempt | 1, which was fixed |

The one wrong answer ran without error: a 3-month rolling average that averaged single orders instead of
monthly revenue. Checking only that SQL runs would have missed it.

## How it works

```
question + schema + sample rows → LLM → SQL → compile check → run → chart, explanation, follow-ups
                                   ↑              │ error
                                   └── fix ───────┘ up to 3 attempts in total
```

* **Checked before it runs.** `EXPLAIN QUERY PLAN` compiles each query, which catches bad syntax and
  unknown tables or columns without touching the data. The error goes back to the model.
* **Read only.** Generated SQL runs on a connection that refuses anything but reads: no `DROP`,
  `UPDATE`, `ATTACH` or `PRAGMA`.
* **Private uploads.** Each visitor's file goes to its own temporary folder.

## Run

Get a free key at [console.groq.com](https://console.groq.com) and put it in `.env`:

```
GROQ_API_KEY=...
```

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

To host it on Streamlit Community Cloud, set the main file to `dashboard/app.py` and add `GROQ_API_KEY`
under Secrets.

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest                  # offline, no key needed
python scripts/run_eval.py        # the 30-question benchmark, needs a key
```

The tests cover the correction loop, the read-only rule and the dashboard, and re-run all 30 saved
benchmark queries.

## Limitations

* Correctness was judged by one person on one small database (5 tables, 775 orders).
* The correction loop was needed once in 30 questions, so it is barely tested by the benchmark.
* Table names, columns and a few sample rows are sent to Groq. Do not upload confidential data.
* There is no time limit on a slow query.
