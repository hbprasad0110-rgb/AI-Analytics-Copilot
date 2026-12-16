import semantic_metrics


def test_metrics_to_prompt_text_empty(monkeypatch):
    monkeypatch.setattr(semantic_metrics, "list_metrics", lambda org_id: [])
    assert semantic_metrics.metrics_to_prompt_text("org1") == ""


def test_metrics_to_prompt_text_formats_metrics(monkeypatch):
    monkeypatch.setattr(
        semantic_metrics,
        "list_metrics",
        lambda org_id: [{"name": "revenue", "expression": "SUM(amount)", "description": "Total sales"}],
    )
    text = semantic_metrics.metrics_to_prompt_text("org1")
    assert "revenue" in text
    assert "SUM(amount)" in text


def test_delete_metric_executes_scoped_delete(monkeypatch):
    calls = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def execute(self, sql, params):
            calls.append((sql, params))

    class Conn:
        def cursor(self, cursor_factory=None):
            return Cursor()

        def commit(self):
            return None

    class Ctx:
        def __enter__(self):
            return Conn()

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(semantic_metrics, "connection", lambda: Ctx())
    semantic_metrics.delete_metric("org1", "metric1")
    assert calls[0][1] == ("metric1", "org1")
