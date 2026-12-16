# Repository Guide

## Layout

- `frontend/`: React and Vite app. The older Streamlit app is in `frontend/legacy/`.
- `backend/`: FastAPI service, authorization, provider routing, SQL validation, and tests.
- `db/migrations/`: versioned PostgreSQL migrations and migration runner.
- `backend/evals/`: synthetic question/answer cases and evaluation runner.
- `scripts/check.py`: local verification entry point; see `docs/HARNESS.md`.

## Engineering Rules

- Preserve tenant authorization at every data-access boundary and require owner/admin roles for administration.
- Treat model output as untrusted; retain SQL validation and database-side read-only permissions. Never use generated SQL to bypass authorization.
- Never commit credentials, log provider keys, or send customer data to external services without authorization.
- Keep provider fallback explicit, preserve actual-model attribution, and do not substitute fabricated results for failed requests.
- Do not alter existing user data, secrets, or unrelated work during cleanup or tests.
- Update relevant tests and documentation when changing behavior. Run `python scripts/check.py` when dependencies are installed. Offline checks must not call model APIs.
- Live evaluation is opt-in, uses only synthetic data, and can consume quota. Do not run it without an explicit request or approval.
- Passing checks does not establish production readiness or prove tenant isolation. Report untested dependencies and production limitations.
