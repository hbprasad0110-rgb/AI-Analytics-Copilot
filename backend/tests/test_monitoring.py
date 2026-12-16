import json

import auth
import main
import monitoring
import observability
import requests


def test_monitoring_unconfigured(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    assert monitoring.get_langfuse_monitoring("org-a")["status"] == "not_configured"


def test_monitoring_filters_organization_and_hides_sensitive_fields(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "public")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "secret")
    seen = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [
                {"id": "1", "metadata": {"organization_id": "org-a"}, "input": "secret prompt", "level": "ERROR"},
                {"id": "2", "metadata": {"organization_id": "org-b"}, "input": "other tenant"},
                {"id": "3", "metadata": {}},
            ]}

    def get(url, **kwargs):
        seen.update(kwargs)
        return Response()

    monkeypatch.setattr(monitoring.requests, "get", get)
    result = monitoring.get_langfuse_monitoring("org-a")
    assert [row["id"] for row in result["items"]] == ["1"]
    assert "secret prompt" not in json.dumps(result)
    assert json.loads(seen["params"]["filter"])[0]["value"] == "org-a"
    assert seen["timeout"] == 5


def test_monitoring_unavailable_does_not_expose_error(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "public")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "secret")
    def fail(*args, **kwargs):
        raise requests.ConnectionError("sensitive")
    monkeypatch.setattr(monitoring.requests, "get", fail)
    result = monitoring.get_langfuse_monitoring("org-a")
    assert result["status"] == "unavailable"
    assert "sensitive" not in str(result)


def test_monitoring_endpoint_requires_admin(test_client, monkeypatch):
    monkeypatch.setattr(main, "get_langfuse_monitoring", lambda org: {"status": "ok", "organization": org})
    try:
        main.app.dependency_overrides[auth.get_current_user] = lambda: {"role": "viewer", "organization_id": "org-a"}
        assert test_client.get("/admin/monitoring").status_code == 403
        main.app.dependency_overrides[auth.get_current_user] = lambda: {"role": "admin", "organization_id": "org-a"}
        assert test_client.get("/admin/monitoring").json()["organization"] == "org-a"
    finally:
        main.app.dependency_overrides.clear()


def test_trace_organization_context_is_restored(monkeypatch):
    seen = []
    class Client:
        def start_observation(self, **kwargs):
            seen.append(kwargs)
    monkeypatch.setattr(observability, "get_langfuse", lambda: Client())
    with observability.organization_context("org-a"):
        observability.start_generation("plan", "model", "ollama", "prompt")
    observability.start_generation("plan", "model", "ollama", "prompt")
    assert seen[0]["metadata"]["organization_id"] == "org-a"
    assert "organization_id" not in seen[1]["metadata"]
