"""Offline tests: the LLM is replaced by scripted replies, so no API key is needed."""
import pathlib
import sqlite3
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.copilot import SQLCopilot  # noqa: E402
from core.schema_extractor import SchemaExtractor  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "shop.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE orders (id INTEGER, city TEXT, total REAL);"
        "INSERT INTO orders VALUES (1, 'Delhi', 10), (2, 'Pune', 20), (3, 'Delhi', 30);")
    conn.close()
    return str(path)


@pytest.fixture()
def copilot(db, monkeypatch):
    c = SQLCopilot(db, groq_api_key="not-a-real-key")
    monkeypatch.setattr(c, "_explain", lambda *a: "ok")
    monkeypatch.setattr(c, "_suggest_followups", lambda *a: [])
    return c


def script(copilot, monkeypatch, first, *fixes):
    fixes = iter(fixes)
    monkeypatch.setattr(copilot, "_generate_sql", lambda *a: first)
    monkeypatch.setattr(copilot, "_fix_sql", lambda *a: next(fixes))


def test_reads_work(db):
    columns, rows = SchemaExtractor(db).execute_query(
        "WITH t AS (SELECT city, SUM(total) AS s FROM orders GROUP BY city) SELECT * FROM t ORDER BY s DESC")
    assert columns == ["city", "s"] and rows == [("Delhi", 40.0), ("Pune", 20.0)]


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders",
    "DELETE FROM orders",
    "UPDATE orders SET total = 0",
    "INSERT INTO orders VALUES (4, 'x', 1)",
    "ATTACH DATABASE 'other.db' AS other",
    "PRAGMA writable_schema = 1",
    "SELECT 1; DROP TABLE orders",
])
def test_anything_but_a_read_is_refused(db, sql):
    extractor = SchemaExtractor(db)
    assert extractor.validate_sql(sql)[0] is False
    with pytest.raises(Exception):
        extractor.execute_query(sql)
    assert extractor.execute_query("SELECT COUNT(*) FROM orders")[1] == [(3,)]


def test_validator_names_the_missing_column(db):
    ok, error = SchemaExtractor(db).validate_sql("SELECT price FROM orders")
    assert not ok and "price" in error


def test_correct_sql_needs_one_attempt(copilot, monkeypatch):
    script(copilot, monkeypatch, "SELECT COUNT(*) AS n FROM orders")
    result = copilot.run("How many orders?")
    assert (result["attempts"], result["rows"], result["error"]) == (1, [[3]], None)


def test_a_bad_query_is_corrected(copilot, monkeypatch):
    script(copilot, monkeypatch, "SELECT price FROM orders", "SELECT total FROM orders")
    result = copilot.run("Totals?")
    assert result["attempts"] == 2 and result["error"] is None


def test_gives_up_after_three_attempts(copilot, monkeypatch):
    script(copilot, monkeypatch, "SELECT a FROM orders", "SELECT b FROM orders", "SELECT c FROM orders")
    result = copilot.run("Impossible?")
    assert result["attempts"] == 3 and result["error"]


def test_repeated_question_comes_from_the_cache(copilot, monkeypatch):
    script(copilot, monkeypatch, "SELECT 1 AS n")
    copilot.run("One?")
    assert copilot.run("  one? ")["from_cache"] is True


def test_saved_benchmark_queries_still_run():
    """Every benchmark query recorded in results/ must work under the read-only connection."""
    import csv
    extractor = SchemaExtractor(str(ROOT / "data/ecommerce.db"))
    with open(ROOT / "results/eval_results.csv", encoding="utf-8") as f:
        queries = [row["sql"] for row in csv.DictReader(f)]
    assert len(queries) == 30
    for sql in queries:
        assert extractor.validate_sql(sql) == (True, None)
        extractor.execute_query(sql)


def test_dashboard_starts_without_a_key(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    at = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=60).run()
    assert not at.exception


def test_example_button_asks_its_question(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("GROQ_API_KEY", "not-a-real-key")
    asked = []
    def fake_run(self, question):
        asked.append(question)
        return {"sql": "SELECT 1 AS n", "columns": ["n"], "rows": [[1]], "row_count": 1, "explanation": "**22.97%** is <i>under</i> 25%",
                "followups": ["And then?"], "chart_type": "table", "attempts": 1, "from_cache": False, "error": None}
    monkeypatch.setattr(SQLCopilot, "run", fake_run)
    at = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=60).run()
    next(b for b in at.button if b.key == "chip_0").click().run()
    next(b for b in at.button if b.label == "And then?").click().run()
    assert not at.exception
    assert asked == ["Which product category had the highest total revenue?", "And then?"]
    box = next(m.value for m in at.markdown if "explain-box" in m.value and "22.97" in m.value)
    assert "<b>22.97%</b> is &lt;i&gt;under&lt;/i&gt; 25%" in box
