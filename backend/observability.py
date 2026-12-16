from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from contextvars import ContextVar


def init_sentry():
    dsn = os.getenv("SENTRY_DSN")
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration

        sentry_sdk.init(dsn=dsn, integrations=[FastApiIntegration()], traces_sample_rate=0.1)
    except Exception as exc:
        print(f"Sentry initialization failed: {exc}", file=sys.stderr)


_LANGFUSE = None
_ORGANIZATION = ContextVar("observability_organization", default=None)


@contextmanager
def organization_context(organization_id):
    token = _ORGANIZATION.set(str(organization_id))
    try:
        yield
    finally:
        _ORGANIZATION.reset(token)


def get_langfuse():
    global _LANGFUSE
    if _LANGFUSE is not None:
        return _LANGFUSE
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    try:
        from langfuse import Langfuse

        _LANGFUSE = Langfuse()
        return _LANGFUSE
    except Exception as exc:
        print(f"Langfuse initialization failed: {type(exc).__name__}", file=sys.stderr)
        return None


def start_generation(name, model, provider, prompt):
    client = get_langfuse()
    if not client:
        return None
    try:
        kwargs = {"name": name, "as_type": "generation", "model": model,
                  "metadata": {"provider": provider}}
        if _ORGANIZATION.get():
            kwargs["metadata"]["organization_id"] = _ORGANIZATION.get()
        if os.getenv("LANGFUSE_CAPTURE_CONTENT", "false").lower() == "true":
            kwargs["input"] = prompt
        return client.start_observation(**kwargs)
    except Exception as exc:
        print(f"Langfuse observation failed: {type(exc).__name__}", file=sys.stderr)
        return None


def finish_generation(observation, output=None, usage=None, error=False):
    if not observation:
        return
    try:
        kwargs = {}
        if error:
            kwargs.update(level="ERROR", status_message="Model generation failed")
        if output is not None and os.getenv("LANGFUSE_CAPTURE_CONTENT", "false").lower() == "true":
            kwargs["output"] = output
        if usage:
            kwargs["usage_details"] = usage
        observation.update(**kwargs)
        observation.end()
    except Exception as exc:
        print(f"Langfuse observation failed: {type(exc).__name__}", file=sys.stderr)
def log_query_event(question, sql, status, latency_ms, model, org_id, user_id):
    print(
        json.dumps(
            {
                "event": "query",
                **({"question": question, "sql": sql} if os.getenv("LOG_QUERY_CONTENT", "false").lower() == "true" else {}),
                "status": status,
                "latency_ms": latency_ms,
                "model": model,
                "organization_id": str(org_id) if org_id else None,
                "user_id": str(user_id) if user_id else None,
            },
            default=str,
        )
    )
