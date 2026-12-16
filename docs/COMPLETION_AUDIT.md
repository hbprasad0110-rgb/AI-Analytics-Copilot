# AI Copilot Development Guide Completion Audit

This document maps the master development guide modules to repository evidence.

## Module Evidence

| Guide module | Repository evidence |
|---|---|
| Module 1 - SQL Validation Engine | `backend/sql_validator.py`, `backend/tests/test_sql_validation.py` |
| Module 2 - Schema Auto-Discovery | `backend/schema_discovery.py`, `GET /schema`, `backend/tests/test_schema_discovery.py` |
| Module 3 - Query Repair Loop | `repair_sql()` in `backend/llm_ollama.py`, `_answer_question()` in `backend/main.py`, `backend/tests/test_repair_loop.py` |
| Module 4 - Supabase Auth Integration | `backend/auth.py`, `frontend/legacy/pages/0_Login.py`, `frontend/legacy/auth_helpers.py`, `backend/tests/test_auth.py` |
| Module 5 - Multi-Tenant Data Model | `db/migrations/001_multi_tenant.sql`, tenant-aware `backend/db.py`, `backend/tests/test_tenant_isolation.py` |
| Module 6 - Data Source Management | `backend/data_source_service.py`, `/data-sources` endpoints, `frontend/legacy/pages/4_Data_Sources.py`, `backend/tests/test_data_sources.py` |
| Module 7 - Saved Reports and Dashboards | `/reports` and `/dashboard/cards` endpoints, `frontend/legacy/pages/5_Saved_Reports.py`, dashboard pinned cards |
| Module 8 - CSV/DuckDB Upload Analytics | `backend/upload_service.py`, `/upload` endpoints, `frontend/legacy/pages/6_Upload_Analytics.py` |
| Module 9 - Semantic Metric Layer | `backend/semantic_metrics.py`, `/metrics` endpoints, `frontend/legacy/pages/7_Semantic_Metrics.py` |
| Module 10 - Observability and LLM Monitoring | `backend/observability.py`, Langfuse hooks in `backend/llm_ollama.py`, `/admin/metrics` |
| Module 11 - Admin Workspace Panel | `frontend/legacy/pages/8_Admin.py`, `/admin/workspace`, `/admin/system-health`, user role endpoints |
| Module 12 - API Hardening and CI | `.github/workflows/ci.yml`, `ruff.toml`, connection pool in `backend/db.py`, rate limiting in `backend/main.py`, `backend/tests/` |
| Production UI and Demo Flow | `frontend/legacy/ui_helpers.py`, login guards in workflow pages, temporary local credential, Gemini production provider |

## Deployment Evidence

- Render backend blueprint: `render.yaml`
- Backend container: `backend/Dockerfile`
- Local development services: `docker-compose.yml`
- Streamlit secrets template: `frontend/legacy/.streamlit/secrets.toml.example`
- Deployment runbook: `docs/DEPLOYMENT.md`
- Deployment smoke test: `scripts/smoke_test_deployment.py`
- Free-tier keepalive workflow: `.github/workflows/keepalive.yml`
- Gemini-first production model configuration: `backend/llm_ollama.py`, `render.yaml`, `backend/.env.example`

## Verified Locally

- `python -m pytest backend\tests`
- `python -m ruff check .`
- `python -m compileall api frontend`
- `python scripts\audit_guide_completion.py`
- Backend startup reaches `Application startup complete`

## External Verification Required

These depend on provisioned external services and cannot be proven by the repository alone:

- Supabase Auth invite email delivery.
- Sentry event ingestion in a live Sentry project.
- Langfuse trace ingestion in a live Langfuse project.
- Live Render/Streamlit deployment latency and uptime checks.
- Gemini/Ollama model quality against the 20-question benchmark.
- Production Supabase sign-in with real users after the deployed Supabase project is configured.

Use `scripts/smoke_test_deployment.py` after deploying to verify live API/frontend availability and protected endpoint behavior.
