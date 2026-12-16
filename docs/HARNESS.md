# Engineering Harness

The harness combines repository instructions, automated checks, and a small synthetic AI evaluation. It is intentionally lightweight and does not require paid services for its default checks.

## Offline verification

Install backend dependencies in a Python 3.12 environment and run `npm ci` in `frontend/`, then run from the repository root:

```powershell
python scripts/check.py
```

This runs a focused critical-error Ruff baseline, backend tests, reference SQL evaluations, frontend tests, and the frontend build. Use `python scripts/check.py --backend-only` for the subset used in the backend CI job. The baseline is not full lint coverage; existing broader Ruff findings still need attention. Frontend tests and build also run in their own CI job.

The offline evaluation checks that reference SQL is accepted by the application's SQL validator and gives expected results on a tiny synthetic SQLite dataset. It uses an SQLite authorizer and a limited function allowlist. These cases validate the harness and catch some regressions; they do not measure a model's quality and are not a security proof for PostgreSQL.

## Optional live model evaluation

After configuring keys in `backend/.env`, explicitly run one provider at a time:

```powershell
python backend/evals/run.py --live gemini
python backend/evals/run.py --live nvidia
```

These calls send only the synthetic schema and questions in `backend/evals/` to the chosen provider and may use quota or incur charges. Gemini-to-NVIDIA fallback is disabled for the Gemini evaluation so results are attributable. The runner does not modify your application database; it validates generated SQL, then runs it against an in-memory SQLite database with an authorizer. Some valid PostgreSQL queries may not work in SQLite. The cases are small and can be passed by coincidental answers, so results are indicative, not a production benchmark. Review provider data handling and local logs before use.

## Boundaries and remaining work

- Existing provider and monitoring tests cover mocked fallback, privacy, and admin access. Add real integration and end-to-end tests with isolated PostgreSQL tenants before production.
- Some existing tenant tests are illustrative and do not test a real database. Passing them is not proof of tenant isolation.
- Langfuse is optional and requires a running compatible server and keys. It gives traces and usage information, not correctness guarantees.
- Real provider responses, deployment configuration, database permissions, performance, security review, and React authentication remain separate release checks.
