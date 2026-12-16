"""Offline reference evaluation; optionally evaluate one live model on synthetic data."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from sql_validator import validate_sql  # noqa: E402

SCHEMA = """Table: orders (order_id integer, status text)
Table: order_items (order_id integer, product text, quantity integer, price integer)"""
CASES = Path(__file__).with_name("cases.json")


def evaluate_sql(sql, expected_rows):
    safe, reason = validate_sql(sql, {"orders", "order_items"})
    if not safe:
        return False, f"SQL validation failed: {reason}"
    db = sqlite3.connect(":memory:")
    try:
        db.executescript("""
            CREATE TABLE orders (order_id INTEGER, status TEXT);
            CREATE TABLE order_items (order_id INTEGER, product TEXT, quantity INTEGER, price INTEGER);
            INSERT INTO orders VALUES (1, 'delivered'), (2, 'delivered'), (3, 'processing');
            INSERT INTO order_items VALUES (1, 'Mouse', 2, 10), (2, 'Mouse', 1, 15), (3, 'Keyboard', 1, 20);
        """)
        def authorize(action, arg1, arg2, database, source):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and arg1 in {"orders", "order_items"}:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in {"count", "sum"}:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        db.set_authorizer(authorize)
        actual = [list(row) for row in db.execute(sql).fetchall()]
        return actual == expected_rows, "answer matches" if actual == expected_rows else "answer differs"
    except sqlite3.Error:
        return False, "SQL could not be evaluated against the synthetic SQLite data"
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", choices=("gemini", "nvidia"), help="Use this hosted provider; consumes quota")
    args = parser.parse_args()
    if args.live:
        import env_config  # noqa: F401
        import llm_ollama as llm
        llm.LLM_PROVIDER = args.live
        llm.ALLOW_OLLAMA_FALLBACK = False
        if args.live == "gemini":
            llm.NVIDIA_API_KEY = ""
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    failures = 0
    for case in cases:
        try:
            sql = (llm.generate_plan(case["question"], schema_text=SCHEMA, rag_context="").get("sql", "")
                   if args.live else case["reference_sql"])
            passed, message = evaluate_sql(sql, case["expected_rows"])
        except Exception as exc:
            passed, message = False, f"provider error ({type(exc).__name__})"
        print(f"{'PASS' if passed else 'FAIL'} {case['id']}: {message}")
        failures += not passed
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
