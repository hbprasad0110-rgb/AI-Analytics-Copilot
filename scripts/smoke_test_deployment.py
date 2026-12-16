from __future__ import annotations

import argparse
import sys
import time

import requests


def check(name: str, method: str, url: str, **kwargs) -> bool:
    started = time.perf_counter()
    try:
        response = requests.request(method, url, timeout=kwargs.pop("timeout", 30), **kwargs)
    except Exception as exc:
        print(f"FAIL {name}: {exc}")
        return False
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if response.ok:
        print(f"OK   {name}: {response.status_code} in {elapsed_ms} ms")
        return True
    print(f"FAIL {name}: {response.status_code} in {elapsed_ms} ms - {response.text[:300]}")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test a deployed AI Analytics Copilot environment.")
    parser.add_argument("--api-url", required=True, help="Base API URL, e.g. https://api.example.com")
    parser.add_argument("--frontend-url", help="Frontend URL, e.g. https://app.streamlit.app")
    parser.add_argument("--token", help="Bearer token for protected endpoints")
    parser.add_argument("--ask", default="", help="Optional question to send to /ask")
    args = parser.parse_args()

    api_url = args.api_url.rstrip("/")
    headers = {"Authorization": f"Bearer {args.token}"} if args.token else {}

    checks = [
        check("api health", "GET", f"{api_url}/health"),
    ]

    if args.frontend_url:
        checks.append(check("frontend", "GET", args.frontend_url, timeout=60))

    if args.token:
        checks.extend(
            [
                check("me", "GET", f"{api_url}/me", headers=headers),
                check("schema", "GET", f"{api_url}/schema", headers=headers),
                check("history", "GET", f"{api_url}/history", headers=headers),
                check("admin metrics", "GET", f"{api_url}/admin/metrics", headers=headers),
            ]
        )

    if args.ask:
        checks.append(
            check(
                "ask",
                "POST",
                f"{api_url}/ask",
                headers=headers,
                json={"question": args.ask},
                timeout=180,
            )
        )

    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
