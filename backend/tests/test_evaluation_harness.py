import importlib.util
import json
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "evals" / "run.py"
SPEC = importlib.util.spec_from_file_location("evaluation_runner", PATH)
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


@pytest.mark.parametrize("case", json.loads(runner.CASES.read_text(encoding="utf-8")), ids=lambda case: case["id"])
def test_reference_answers(case):
    assert runner.evaluate_sql(case["reference_sql"], case["expected_rows"])[0]


@pytest.mark.parametrize("sql", [
    "DELETE FROM orders",
    "SELECT * FROM users LIMIT 1",
    "SELECT load_extension('anything') FROM orders LIMIT 1",
    "SELECT * FROM orders LIMIT 1; DROP TABLE orders",
])
def test_eval_blocks_unsafe_queries(sql):
    assert not runner.evaluate_sql(sql, [])[0]


def test_eval_rejects_wrong_answer():
    assert not runner.evaluate_sql("SELECT COUNT(*) FROM orders LIMIT 1", [[999]])[0]
