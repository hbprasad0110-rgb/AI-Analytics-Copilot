import pytest
from fastapi import HTTPException
from starlette.datastructures import Headers

import main
import upload_service


USER = {"user_id": "u1", "organization_id": "o1", "role": "owner", "email": "dev@example.com"}


def test_repair_loop_retries_and_returns_repaired(monkeypatch):
    calls = {"run": 0}
    monkeypatch.setattr(main, "retrieve_context", lambda question, k=5: "")
    monkeypatch.setattr(main, "discover_schema", lambda: {"tables": {"orders": {"columns": []}}})
    monkeypatch.setattr(main, "metrics_to_prompt_text", lambda org_id: "")
    monkeypatch.setattr(
        main,
        "generate_plan",
        lambda *args, **kwargs: {"sql": "SELECT missing FROM orders LIMIT 1", "insights": [], "chart": {"type": "none"}},
    )
    monkeypatch.setattr(
        main,
        "repair_sql",
        lambda *args, **kwargs: {"sql": "SELECT order_id FROM orders LIMIT 1", "insights": ["repaired"], "chart": {"type": "none"}},
    )
    monkeypatch.setattr(main, "save_history", lambda *args, **kwargs: None)

    def fake_run(sql, params=None):
        calls["run"] += 1
        if calls["run"] == 1:
            raise RuntimeError("column missing does not exist")
        return [{"order_id": 1}]

    monkeypatch.setattr(main, "run_sql", fake_run)
    answer = main._answer_question("show orders", USER)
    assert answer["status"] == "repaired"
    assert calls["run"] == 2


@pytest.mark.anyio
async def test_upload_too_large_returns_413(monkeypatch):
    class FakeUpload:
        filename = "too-large.csv"

        async def read(self):
            return b"x"

    monkeypatch.setattr(main, "create_upload_session", lambda *args, **kwargs: (_ for _ in ()).throw(ValueError("File exceeds 50 MB limit")))
    with pytest.raises(HTTPException) as exc:
        await main.upload_file(FakeUpload(), {"user_id": "u1", "organization_id": "o1", "role": "owner"})
    assert exc.value.status_code == 413


def test_upload_service_falls_back_to_sqlite_when_duckdb_missing(monkeypatch):
    def missing_duckdb():
        raise ModuleNotFoundError("duckdb")

    monkeypatch.setattr(upload_service, "_duckdb", missing_duckdb)
    session = upload_service.create_upload_session(
        b"month,revenue\nJan,100\nFeb,150\nJan,25\n",
        "sample.csv",
        "org1",
        "user1",
    )
    rows = upload_service.query_upload_session(
        session["session_id"],
        "SELECT month, SUM(revenue) AS revenue FROM uploaded_data GROUP BY month ORDER BY month LIMIT 200",
    )
    assert rows == [{"month": "Feb", "revenue": 150}, {"month": "Jan", "revenue": 125}]


@pytest.mark.anyio
async def test_rate_limit_handler_sets_retry_after():
    if main.RateLimitExceeded is None:
        assert main.limiter is None
        return

    request = type("Request", (), {"headers": Headers({})})()
    response = await main.rate_limit_handler(request, main.RateLimitExceeded("30/minute"))
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
