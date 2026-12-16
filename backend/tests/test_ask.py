import pytest
from fastapi import HTTPException

import main
import llm_ollama


USER = {"user_id": "u1", "organization_id": "o1", "role": "owner", "email": "dev@example.com"}


def test_answer_question_success(monkeypatch):
    monkeypatch.setattr(main, "retrieve_context", lambda question, k=5: "")
    monkeypatch.setattr(main, "discover_schema", lambda: {"tables": {"orders": {"columns": []}}})
    monkeypatch.setattr(main, "metrics_to_prompt_text", lambda org_id: "")
    monkeypatch.setattr(
        main,
        "generate_plan",
        lambda *args, **kwargs: {"sql": "SELECT * FROM orders LIMIT 1", "insights": [], "chart": {"type": "none"}},
    )
    monkeypatch.setattr(main, "run_sql", lambda sql, params=None: [{"order_id": 1}])
    monkeypatch.setattr(main, "save_history", lambda *args, **kwargs: None)
    answer = main._answer_question("orders", USER)
    assert answer["status"] == "success"


def test_answer_question_empty_question():
    with pytest.raises(HTTPException) as exc:
        main._answer_question(" ", USER)
    assert exc.value.status_code == 400


def test_answer_question_blocks_bad_sql(monkeypatch):
    monkeypatch.setattr(main, "retrieve_context", lambda question, k=5: "")
    monkeypatch.setattr(main, "discover_schema", lambda: {"tables": {"orders": {"columns": []}}})
    monkeypatch.setattr(main, "metrics_to_prompt_text", lambda org_id: "")
    monkeypatch.setattr(
        main,
        "generate_plan",
        lambda *args, **kwargs: {"sql": "DROP TABLE orders", "insights": [], "chart": {"type": "none"}},
    )
    with pytest.raises(HTTPException) as exc:
        main._answer_question("break it", USER)
    assert exc.value.status_code == 400


def test_deterministic_fallback_uses_main_schema_for_normal_questions():
    plan = llm_ollama._deterministic_plan(
        "Top 5 products by revenue",
        "Schema:\nTable: orders\nContext mentions uploaded_data only as an example.",
    )
    assert "order_items" in plan["sql"]
    assert "uploaded_data" not in plan["sql"]


def test_deterministic_fallback_uses_uploaded_schema_only_for_uploads():
    plan = llm_ollama._deterministic_plan(
        "Show revenue by month",
        "Database schema (DuckDB):\n\nTable: uploaded_data\n  - month (object)\n  - revenue (int64)",
    )
    assert "uploaded_data" in plan["sql"]
    assert "orders" not in plan["sql"]
