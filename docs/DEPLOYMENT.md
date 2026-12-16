# Deployment Guide

## Current Production Blockers

Production default-database analytics, report creation, and dashboard-card execution
are intentionally disabled until tenant-safe query and report isolation are in place.
Use only an isolated, read-only PostgreSQL data source for production queries. This
guard does not replace the remaining authentication, database-permission, tenant
isolation, and security work; do not deploy for real customer data yet.

Production JWT validation requires `SUPABASE_URL` and `SUPABASE_JWT_SECRET` for
the configured project's HS256 signing key. Tokens must include the authenticated
audience, the project's Auth issuer, subject, and expiration. Local demo access is
available only with `ENV=development` and `ALLOW_DEV_AUTH=true` and no JWT secret.

This project is designed for free-tier deployment with:

- Backend: Render Web Service
- Frontend: Streamlit Community Cloud
- Database/Auth: Supabase
- Production LLM: Gemini API
- Error tracking: Sentry
- LLM tracing: Langfuse

## Backend on Render

1. Create a Render Blueprint from `render.yaml`.
2. Set the secret environment variables listed in `backend/.env.example`.
3. Set `GEMINI_API_KEY`, keep `LLM_PROVIDER=gemini`, and keep `ALLOW_OLLAMA_FALLBACK=false` plus `ALLOW_DETERMINISTIC_LLM_FALLBACK=false` in production.
4. Set `CORS_ORIGINS` to the exact Streamlit app URL.
5. Deploy the service.
6. Verify:

```powershell
python scripts\smoke_test_deployment.py --api-url https://your-render-service.onrender.com
```

## Frontend on Streamlit Community Cloud

1. Create a Streamlit app pointing to `frontend/legacy/app.py`.
2. Add secrets:

```toml
API_URL = "https://your-render-service.onrender.com"
SUPABASE_URL = "https://your-project.supabase.co"
SUPABASE_ANON_KEY = "your-anon-key"
DEMO_EMAIL = ""
DEMO_PASSWORD = ""
```

3. Verify:

```powershell
python scripts\smoke_test_deployment.py --api-url https://your-render-service.onrender.com --frontend-url https://your-app.streamlit.app
```

For local end-to-end functional testing:

```powershell
python scripts\functional_smoke.py --api-url http://127.0.0.1:8000 --frontend-url http://127.0.0.1:8501 --token local-dev-token
```

## Supabase

Run `db/migrations/001_multi_tenant.sql` against the Supabase Postgres database, or run:

```powershell
python db\migrations\run_migrations.py
```

Create the first workspace owner in the `users` table with the same email used for Supabase Auth.

The temporary demo credential in `frontend/legacy/.streamlit/secrets.toml.example` is only for local validation. Production traffic should use Supabase Auth users and a configured `SUPABASE_JWT_SECRET`.

## Observability

Set:

- `SENTRY_DSN`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`

Then call `/ask` once and confirm:

- Sentry receives backend exceptions when an exception is triggered.
- Langfuse receives a generation trace with model, prompt, latency, usage metadata, and provider metadata.

## Free-Tier Keepalive

Set GitHub repository secrets:

- `API_HEALTH_URL`
- `FRONTEND_URL`

The `keepalive.yml` workflow pings both URLs on a schedule.
