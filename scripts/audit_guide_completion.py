from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


CHECKS = {
    "Module 1 - SQL Validation Engine": {
        "files": ["backend/sql_validator.py", "backend/tests/test_sql_validation.py"],
        "contains": {
            "backend/sql_validator.py": ["def validate_sql", "sqlglot.parse", "FORBIDDEN_FUNCTIONS"],
            "backend/tests/test_sql_validation.py": ["test_blocks_drop_table", "test_requires_limit", "test_allows_subquery"],
        },
    },
    "Module 2 - Schema Auto-Discovery": {
        "files": ["backend/schema_discovery.py"],
        "contains": {
            "backend/schema_discovery.py": ["def discover_schema", "def schema_to_prompt_text", "TTL_SECONDS"],
            "backend/main.py": ['@app.get("/schema")'],
        },
    },
    "Module 3 - Query Repair Loop": {
        "files": ["backend/tests/test_repair_loop.py"],
        "contains": {
            "backend/llm_ollama.py": ["def repair_sql"],
            "backend/main.py": ["repair_sql(", 'status = "repaired"'],
            "backend/tests/test_repair_loop.py": ["test_repair_loop_retries_and_returns_repaired"],
        },
    },
    "Module 4 - Supabase Auth Integration": {
        "files": ["backend/auth.py", "frontend/legacy/auth_helpers.py", "frontend/legacy/pages/0_Login.py"],
        "contains": {
            "backend/auth.py": ["def get_current_user", "SUPABASE_JWT_SECRET", "def require_role"],
            "frontend/legacy/pages/0_Login.py": ["create_client", "sign_in_with_password"],
        },
    },
    "Module 5 - Multi-Tenant Data Model": {
        "files": ["db/migrations/001_multi_tenant.sql", "db/migrations/run_migrations.py"],
        "contains": {
            "db/migrations/001_multi_tenant.sql": [
                "CREATE TABLE IF NOT EXISTS organizations",
                "CREATE TABLE IF NOT EXISTS users",
                "CREATE TABLE IF NOT EXISTS data_sources",
                "CREATE TABLE IF NOT EXISTS saved_reports",
                "ALTER TABLE query_history ADD COLUMN IF NOT EXISTS organization_id",
            ],
            "backend/db.py": ["def save_history", "organization_id", "def list_history"],
        },
    },
    "Module 6 - Data Source Management": {
        "files": ["backend/data_source_service.py", "frontend/legacy/pages/4_Data_Sources.py"],
        "contains": {
            "backend/data_source_service.py": ["def encrypt_config", "def decrypt_config", "def refresh_schema", "def run_data_source_sql"],
            "backend/main.py": ['@app.get("/data-sources")', '@app.post("/data-sources")', '@app.delete("/data-sources/{ds_id}")'],
        },
    },
    "Module 7 - Saved Reports and Dashboards": {
        "files": ["frontend/legacy/pages/5_Saved_Reports.py"],
        "contains": {
            "backend/main.py": ['@app.post("/reports")', '@app.get("/reports")', '@app.post("/dashboard/cards")'],
            "frontend/legacy/pages/2_Ask_Copilot.py": ["Save report"],
            "frontend/legacy/pages/1_Dashboard.py": ["Pinned Reports"],
        },
    },
    "Module 8 - CSV / DuckDB Upload Analytics": {
        "files": ["backend/upload_service.py", "frontend/legacy/pages/6_Upload_Analytics.py"],
        "contains": {
            "backend/upload_service.py": ["duckdb", "MAX_BYTES", "SESSION_TTL_SECONDS"],
            "backend/main.py": ['@app.post("/upload")', '@app.post("/upload/{session_id}/ask")', "status_code = 413"],
        },
    },
    "Module 9 - Semantic Metric Layer": {
        "files": ["backend/semantic_metrics.py", "frontend/legacy/pages/7_Semantic_Metrics.py"],
        "contains": {
            "backend/semantic_metrics.py": ["def create_metric", "def metrics_to_prompt_text"],
            "backend/main.py": ['@app.get("/metrics")', '@app.post("/metrics")', "metrics_to_prompt_text"],
        },
    },
    "Module 10 - Observability and LLM Monitoring": {
        "files": ["backend/observability.py"],
        "contains": {
            "backend/observability.py": ["def init_sentry", "def get_langfuse", "def log_query_event"],
            "backend/llm_ollama.py": ["start_generation", "finish_generation", "usage", "GEMINI_MODEL", "gemini-3.5-flash"],
            "backend/main.py": ['@app.get("/admin/metrics")'],
        },
    },
    "Production UI and Demo Flow": {
        "files": ["frontend/legacy/ui_helpers.py", "frontend/legacy/pages/0_Login.py"],
        "contains": {
            "frontend/legacy/auth_helpers.py": ["def require_login", "def get_demo_credentials", "local-dev-token"],
            "frontend/legacy/ui_helpers.py": ["def apply_theme", "def page_header", "def sidebar_status"],
            "frontend/legacy/pages/0_Login.py": ["Temporary credential", "Continue with demo", "get_demo_credentials"],
            "frontend/legacy/pages/1_Dashboard.py": ["require_login()", "page_header("],
            "frontend/legacy/pages/2_Ask_Copilot.py": ["require_login()", "render_chart"],
        },
    },
    "Module 11 - Admin Workspace Panel": {
        "files": ["frontend/legacy/pages/8_Admin.py"],
        "contains": {
            "backend/main.py": ['@app.get("/admin/workspace")', '@app.get("/admin/system-health")', '@app.patch("/admin/users/{target_user_id}/role")'],
            "frontend/legacy/pages/8_Admin.py": ["Admin access required", "Invite user", "System Health"],
        },
    },
    "Module 12 - API Hardening and CI": {
        "files": [".github/workflows/ci.yml", "ruff.toml"],
        "contains": {
            "backend/db.py": ["SimpleConnectionPool"],
            "backend/main.py": ['@rate_limit("30/minute")', "Retry-After"],
            ".github/workflows/ci.yml": ["postgres:16", "pytest backend/tests", "ruff check"],
            "ruff.toml": ["line-length = 120", 'target-version = "py312"'],
        },
    },
    "Deployment and Operations": {
        "files": ["render.yaml", "docker-compose.yml", "docs/DEPLOYMENT.md", "scripts/smoke_test_deployment.py", ".github/workflows/keepalive.yml"],
        "contains": {
            "docs/COMPLETION_AUDIT.md": ["Module Evidence", "Deployment Evidence", "External Verification Required"],
            "README.md": ["Implemented Modules", "Verification", "Deployment smoke test"],
        },
    },
}


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def audit() -> list[str]:
    failures: list[str] = []
    for module, spec in CHECKS.items():
        for file_name in spec.get("files", []):
            if not (ROOT / file_name).exists():
                failures.append(f"{module}: missing {file_name}")
        for file_name, needles in spec.get("contains", {}).items():
            path = ROOT / file_name
            if not path.exists():
                failures.append(f"{module}: missing {file_name}")
                continue
            content = read(file_name)
            for needle in needles:
                if needle not in content:
                    failures.append(f"{module}: {file_name} missing {needle!r}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit implementation coverage against the master development guide.")
    parser.parse_args()
    failures = audit()
    if failures:
        print("Guide completion audit failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"Guide completion audit passed for {len(CHECKS)} requirement groups.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
