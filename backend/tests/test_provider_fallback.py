import pytest
import requests

import llm_ollama as llm


def test_gemini_quota_uses_nvidia(monkeypatch):
    monkeypatch.setattr(llm, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "gemini-test")
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", "nvidia-test")
    monkeypatch.setattr(llm, "_call_gemini", lambda *_: (_ for _ in ()).throw(llm.ModelUnavailable("quota")))
    monkeypatch.setattr(llm, "_call_nvidia", lambda *_: {"sql": "SELECT 1", "_model": "nvidia"})
    assert llm._call_llm("question", "plan")["_model"] == "nvidia"


def test_http_quota_routes_to_nvidia(monkeypatch):
    monkeypatch.setattr(llm, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "gemini-test")
    monkeypatch.setattr(llm, "GEMINI_FALLBACK_MODELS", [])
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", "nvidia-test")
    calls = []
    class Response:
        def __init__(self, quota):
            self.status_code = 429 if quota else 200
            self.ok = not quota
        def json(self):
            return {"choices": [{"message": {"content": '{"sql":"SELECT 1"}'}, "finish_reason": "stop"}]}
    def post(url, **kwargs):
        calls.append(url)
        return Response("generativelanguage" in url)
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(llm, "start_generation", lambda *args: None)
    assert llm._call_llm("prompt", "plan")["_model"] == llm.NVIDIA_MODEL
    assert len(calls) == 2


def test_gemini_rejected_credentials_do_not_trigger_fallback(monkeypatch):
    monkeypatch.setattr(llm, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "bad-key")
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", "other-key")
    monkeypatch.setattr(llm, "_call_gemini", lambda *_: (_ for _ in ()).throw(RuntimeError("rejected")))
    monkeypatch.setattr(llm, "_call_nvidia", lambda *_: pytest.fail("Unexpected fallback"))
    with pytest.raises(RuntimeError, match="rejected"):
        llm._call_llm("question", "plan")


def test_nvidia_request_parses_final_content_and_usage(monkeypatch):
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", "secret")
    seen = {}
    class Response:
        ok = True
        def json(self):
            return {"choices": [{"message": {"content": '{"sql":"SELECT 1"}', "reasoning_content": "private"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 4, "completion_tokens": 6}}
    def post(url, **kwargs):
        seen.update(kwargs)
        return Response()
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(llm, "start_generation", lambda *args: "trace")
    monkeypatch.setattr(llm, "finish_generation", lambda *args, **kwargs: seen.update(trace=kwargs))
    result = llm._call_nvidia("prompt", "plan")
    assert result == {"sql": "SELECT 1", "_model": llm.NVIDIA_MODEL}
    assert seen["json"]["stream"] is False
    assert seen["trace"]["usage"] == {"input": 4, "output": 6}
    assert "private" not in str(result)


def test_exhausted_nvidia_does_not_silently_generate_a_fake_answer(monkeypatch):
    monkeypatch.setattr(llm, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "key")
    monkeypatch.setattr(llm, "NVIDIA_API_KEY", "key")
    monkeypatch.setattr(llm, "ALLOW_OLLAMA_FALLBACK", False)
    def fail(*args):
        raise llm.ModelUnavailable("unavailable")
    monkeypatch.setattr(llm, "_call_gemini", fail)
    monkeypatch.setattr(llm, "_call_nvidia", fail)
    with pytest.raises(llm.ModelUnavailable):
        llm._call_llm("question", "plan")
