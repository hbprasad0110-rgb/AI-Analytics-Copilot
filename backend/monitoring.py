"""Tenant-scoped, bounded monitoring from Langfuse's observations API."""
import json
import os
from datetime import UTC, datetime, timedelta

import requests


def get_langfuse_monitoring(organization_id):
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    if not public_key or not secret_key:
        return {"status": "not_configured", "items": []}

    now = datetime.now(UTC)
    org = str(organization_id)
    params = {
        "fromStartTime": (now - timedelta(hours=24)).isoformat(),
        "toStartTime": now.isoformat(),
        "limit": 100,
        "fields": "core,basic,details,usage",
        "filter": json.dumps([{"type": "stringObject", "column": "metadata", "key": "organization_id", "operator": "=", "value": org}]),
    }
    base_url = os.getenv("LANGFUSE_BASE_URL", "http://localhost:3000").rstrip("/")
    try:
        response = requests.get(f"{base_url}/api/public/v2/observations", params=params,
                                auth=(public_key, secret_key), timeout=5)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise TypeError("Unexpected Langfuse response")
        # Recheck the tenant tag even when the upstream filter is present.
        rows = [row for row in payload["data"] if isinstance(row, dict)
                and isinstance(row.get("metadata"), dict)
                and row["metadata"].get("organization_id") == org]
        items = []
        for row in rows:
            usage = row.get("usageDetails") or {}
            if not isinstance(usage, dict):
                usage = {}
            items.append({"id": row.get("id"), "name": row.get("name"),
                          "model": row.get("providedModelName") or row.get("model"),
                          "level": row.get("level"), "started_at": row.get("startTime"),
                          "ended_at": row.get("endTime"), "usage": {
                              key: value for key, value in usage.items()
                              if key in {"input", "output", "total"} and isinstance(value, (int, float))}})
        return {"status": "ok", "items": items, "sample_limit": 100,
                "window_hours": 24, "checked_at": now.isoformat()}
    except (requests.RequestException, ValueError, TypeError):
        return {"status": "unavailable", "items": [], "checked_at": now.isoformat()}
