from __future__ import annotations

import argparse
import io
import sys
import time
from collections.abc import Callable

import requests


class SmokeFailure(RuntimeError):
    pass


def _request(name: str, method: str, url: str, **kwargs) -> requests.Response:
    started = time.perf_counter()
    response = requests.request(method, url, timeout=kwargs.pop("timeout", 60), **kwargs)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if not response.ok:
        raise SmokeFailure(f"{name}: {response.status_code} in {elapsed_ms} ms - {response.text[:500]}")
    print(f"OK   {name}: {response.status_code} in {elapsed_ms} ms")
    return response


def _cleanup(cleanups: list[Callable[[], None]]) -> None:
    while cleanups:
        cleanup = cleanups.pop()
        try:
            cleanup()
        except Exception as exc:
            print(f"WARN cleanup failed: {exc}")


def run(api_url: str, frontend_url: str | None, token: str) -> int:
    api_url = api_url.rstrip("/")
    headers = {"Authorization": f"Bearer {token}"}
    cleanups: list[Callable[[], None]] = []

    try:
        _request("api health", "GET", f"{api_url}/health")
        if frontend_url:
            _request("frontend shell", "GET", frontend_url, timeout=30)

        me = _request("me", "GET", f"{api_url}/me", headers=headers).json()["user"]
        print(f"INFO user={me.get('email', me.get('user_id'))} role={me.get('role')}")

        _request("schema", "GET", f"{api_url}/schema", headers=headers)
        _request("dashboard kpis", "GET", f"{api_url}/dashboard/kpis", headers=headers)
        _request("dashboard trend", "GET", f"{api_url}/dashboard/revenue_trend", headers=headers)
        _request("dashboard top products", "GET", f"{api_url}/dashboard/top_products", headers=headers)
        _request("history", "GET", f"{api_url}/history?limit=10", headers=headers)
        _request("data sources list", "GET", f"{api_url}/data-sources", headers=headers)
        _request("semantic metrics list", "GET", f"{api_url}/semantic-metrics", headers=headers)
        _request("reports list", "GET", f"{api_url}/reports", headers=headers)
        _request("dashboard cards list", "GET", f"{api_url}/dashboard/cards", headers=headers)
        _request("admin metrics", "GET", f"{api_url}/admin/metrics", headers=headers)
        _request("admin workspace", "GET", f"{api_url}/admin/workspace", headers=headers)
        _request("admin system health", "GET", f"{api_url}/admin/system-health", headers=headers)

        ask = _request(
            "ask top products",
            "POST",
            f"{api_url}/ask",
            headers=headers,
            json={"question": "Top 5 products by revenue"},
            timeout=180,
        ).json()
        if not ask.get("sql") or not isinstance(ask.get("data"), list):
            raise SmokeFailure("ask top products: response missing sql or data list")

        metric = _request(
            "semantic metric create",
            "POST",
            f"{api_url}/semantic-metrics",
            headers=headers,
            json={
                "name": f"smoke_metric_{int(time.time())}",
                "expression": "SUM(order_items.quantity * order_items.price)",
                "description": "Temporary smoke-test metric",
            },
        ).json()
        metric_id = metric["id"]
        cleanups.append(lambda metric_id=metric_id: _request("semantic metric cleanup", "DELETE", f"{api_url}/semantic-metrics/{metric_id}", headers=headers))

        report = _request(
            "report create",
            "POST",
            f"{api_url}/reports",
            headers=headers,
            json={
                "title": f"Smoke Report {int(time.time())}",
                "question": "Top 5 products by revenue",
                "sql": ask["sql"],
                "chart_config": ask.get("chart", {}),
                "is_shared": False,
            },
        ).json()
        report_id = report["id"]
        cleanups.append(lambda report_id=report_id: _request("report cleanup", "DELETE", f"{api_url}/reports/{report_id}", headers=headers))
        _request("report share", "PATCH", f"{api_url}/reports/{report_id}/share", headers=headers, json={"is_shared": True})
        card = _request(
            "dashboard card create",
            "POST",
            f"{api_url}/dashboard/cards",
            headers=headers,
            json={"saved_report_id": report_id, "position": 99},
        ).json()
        card_id = card["id"]
        cleanups.append(lambda card_id=card_id: _request("dashboard card cleanup", "DELETE", f"{api_url}/dashboard/cards/{card_id}", headers=headers))

        _request(
            "data source test invalid",
            "POST",
            f"{api_url}/data-sources/test",
            headers=headers,
            json={"connection_config": {"host": "127.0.0.1", "port": 1, "database": "missing", "user": "missing", "password": "missing"}},
        )

        csv = b"month,revenue\nJan,100\nFeb,150\nMar,120\n"
        upload = _request(
            "upload csv",
            "POST",
            f"{api_url}/upload",
            headers=headers,
            files={"file": ("smoke.csv", io.BytesIO(csv), "text/csv")},
            timeout=120,
        ).json()
        if not upload.get("session_id"):
            raise SmokeFailure("upload csv: missing session_id")

        _request(
            "upload ask",
            "POST",
            f"{api_url}/upload/{upload['session_id']}/ask",
            headers=headers,
            json={"question": "Show revenue by month"},
            timeout=180,
        )
    except SmokeFailure as exc:
        print(f"FAIL {exc}")
        return 1
    finally:
        _cleanup(cleanups)

    print("Functional smoke passed.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run end-to-end functional checks against a running local/deployed app.")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--frontend-url", default="http://127.0.0.1:8501")
    parser.add_argument("--token", default="local-dev-token")
    args = parser.parse_args()
    return run(args.api_url, args.frontend_url, args.token)


if __name__ == "__main__":
    sys.exit(main())
