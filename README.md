# AI Analytics Copilot

AI Analytics Copilot is a multi-tenant natural-language analytics workspace. Users ask business questions, the backend retrieves schema and business context, generates safe SQL, validates it with a parser, executes it, and returns data, insights, charts, saved reports, and dashboard cards.

## Implemented Modules

- SQL validation with `sqlglot`
- Live PostgreSQL schema discovery with TTL caching
- Query repair loop after SQL execution failures
- Supabase JWT auth integration with local development fallback
- Multi-tenant organizations, users, roles, query history, reports, dashboards, metrics, and audit logs
- Data source management with encrypted connection config support
- Saved reports and dashboard cards
- CSV/Excel upload analytics with DuckDB sessions
- Semantic metric layer injected into prompt context
- Sentry, Langfuse, structured query logs, and admin metrics hooks
- Admin workspace panel for users, usage, query history export, data sources, audit logs, and system health
- API hardening with connection pooling, rate limiting, tests, Ruff, and CI
- React workspace with database, upload, and administration views
- Local Ollama model integration and optional Langfuse tracing
- Legacy Streamlit workspace with a development-only demo flow

## Project Structure

```text
frontend/            React application, with legacy Streamlit in frontend/legacy/
backend/             FastAPI service, retrieval, and backend tests
db/                  SQL migrations and migration runner
docs/                Setup, deployment, and implementation notes
scripts/             Audit and smoke-test utilities
docker-compose.yml   Local PostgreSQL and API services
```

The legacy Streamlit application remains available while its authentication and other workflows are migrated to React. The React app and API still require additional authentication, security, and end-to-end work before production use.

## Local Setup

Use Python 3.12.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Set environment variables for your local PostgreSQL database and model provider. For the open-source learning setup, use Ollama as described in [docs/OPEN_SOURCE_AI.md](docs/OPEN_SOURCE_AI.md). Loading `backend/.env` is not automatic for every entry point; export variables in your shell or use an environment manager.

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=copilot_db
DB_USER=postgres
DB_PASSWORD=your-password
ENV=development
ALLOW_DEV_AUTH=true
LLM_PROVIDER=ollama
ALLOW_DETERMINISTIC_LLM_FALLBACK=false
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
CORS_ORIGINS=http://localhost:5173
```

Seed demo data:

```powershell
python seed.py
```

Run the backend:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Run the React frontend in another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite. Its development server proxies API requests to `127.0.0.1:8000`. Run `npm test` and `npm run build` from `frontend` to verify it.

To run the legacy Streamlit frontend instead:

```powershell
cd frontend\legacy
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

## Verification

Run the offline engineering harness with `python scripts\check.py` after installing backend and frontend dependencies. See [docs/HARNESS.md](docs/HARNESS.md) for the checks, limitations, and optional synthetic-data model evaluation.

```powershell
python -m pytest backend\tests
python -m ruff check .
python -m compileall backend db frontend\legacy
python scripts\audit_guide_completion.py
python scripts\functional_smoke.py --api-url http://127.0.0.1:8000 --frontend-url http://127.0.0.1:8501 --token local-dev-token
```

Deployment smoke test:

```powershell
python scripts\smoke_test_deployment.py --api-url https://your-api.example.com --frontend-url https://your-streamlit.example.com
```

Add `--token <jwt>` when testing protected routes in production.

## Environment Variables

Backend:

- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `ENV`, `ALLOW_DEV_AUTH` (local demo only)
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
- `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODELS`
- `ALLOW_OLLAMA_FALLBACK`, `ALLOW_DETERMINISTIC_LLM_FALLBACK`, `OLLAMA_URL`, `OLLAMA_MODEL`
- `CORS_ORIGINS`
- `CREDENTIAL_ENCRYPTION_KEY`
- `SENTRY_DSN`
- `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`

Frontend Streamlit secrets:

```toml
API_URL = "http://localhost:8000"
SUPABASE_URL = ""
SUPABASE_ANON_KEY = ""
DEMO_EMAIL = "demo@copilot.local"
DEMO_PASSWORD = "demo-pass"
```

The temporary demo credential is for local flow validation only. Production deployments should configure Supabase Auth and remove or rotate any demo secrets.

## API Highlights

- `POST /ask`
- `GET /schema`
- `GET /history`
- `GET /dashboard/kpis`
- `GET /dashboard/revenue_trend`
- `GET /dashboard/top_products`
- `GET/POST/DELETE /data-sources`
- `GET/POST/DELETE /metrics`
- `GET/POST/DELETE /reports`
- `GET/POST/DELETE /dashboard/cards`
- `POST /upload`
- `POST /upload/{session_id}/ask`
- `GET /admin/metrics`
- `GET /admin/workspace`
- `GET /admin/system-health`

## Notes

Production auth requires Supabase JWT configuration. Local development falls back to a default owner user so the app can run before Supabase is provisioned.
