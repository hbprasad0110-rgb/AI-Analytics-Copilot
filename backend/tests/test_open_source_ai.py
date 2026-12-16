import json
import sys
import types

import llm_ollama
import observability


def test_ollama_uses_langchain_and_reports_usage(monkeypatch):
    calls = {}

    class ChatOllama:
        def __init__(self, **kwargs):
            calls["settings"] = kwargs

        def invoke(self, prompt):
            calls["prompt"] = prompt
            return types.SimpleNamespace(content='{"sql":"SELECT 1"}', usage_metadata={"input_tokens": 8, "output_tokens": 4})

    monkeypatch.setitem(sys.modules, "langchain_ollama", types.SimpleNamespace(ChatOllama=ChatOllama))
    monkeypatch.setattr(llm_ollama, "start_generation", lambda *args: "trace")
    monkeypatch.setattr(llm_ollama, "finish_generation", lambda *args, **kwargs: calls.update(trace=kwargs))
    assert llm_ollama._call_ollama("question", "plan") == {"sql": "SELECT 1", "_model": llm_ollama.OLLAMA_MODEL}
    assert calls["settings"]["format"] == "json"
    assert calls["trace"]["usage"] == {"input": 8, "output": 4}


def test_tracing_omits_content_by_default(monkeypatch):
    calls = {}

    class Observation:
        def update(self, **kwargs):
            calls["update"] = kwargs

        def end(self):
            calls["ended"] = True

    class Client:
        def start_observation(self, **kwargs):
            calls["start"] = kwargs
            return Observation()

    monkeypatch.delenv("LANGFUSE_CAPTURE_CONTENT", raising=False)
    monkeypatch.setattr(observability, "get_langfuse", lambda: Client())
    trace = observability.start_generation("plan", "model", "ollama", "secret prompt")
    observability.finish_generation(trace, output="secret answer", usage={"input": 4})
    assert "input" not in calls["start"]
    assert "output" not in calls["update"]
    assert calls["update"]["usage_details"] == {"input": 4}
    assert calls["ended"]


def test_query_log_omits_sensitive_content(monkeypatch, capsys):
    monkeypatch.delenv("LOG_QUERY_CONTENT", raising=False)
    observability.log_query_event("secret question", "secret sql", "success", 1, "model", None, None)
    event = json.loads(capsys.readouterr().out)
    assert "question" not in event and "sql" not in event
