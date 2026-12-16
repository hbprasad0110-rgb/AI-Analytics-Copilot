# Local AI learning setup

## Gemini with NVIDIA fallback

For hosted inference, set `LLM_PROVIDER=gemini`, `GEMINI_API_KEY`, and `NVIDIA_API_KEY` in `backend/.env` (copy from `backend/.env.example` if needed). Restart the backend after changing it. Choose an available `GEMINI_MODEL` and set `GEMINI_FALLBACK_MODELS` to a comma-separated list, or leave it empty. Gemini is tried first, followed by the configured Gemini alternatives; on quota/rate limits or temporary service failures NVIDIA Nemotron is tried next. Invalid credentials or other rejected requests are surfaced rather than silently sent to another provider. Local Ollama is an additional fallback only when `ALLOW_OLLAMA_FALLBACK=true`. Keep `ALLOW_DETERMINISTIC_LLM_FALLBACK=false`.

`NVIDIA_MODEL`, `NVIDIA_MAX_TOKENS`, `NVIDIA_ENABLE_THINKING`, and `NVIDIA_REASONING_BUDGET` are configurable. The backend requests a non-streamed final answer and does not log the model's reasoning. Langfuse records the actual provider and available token counts; query history records the answering model. Both hosted providers receive the question, schema, and applicable context, so use them only for data you are authorized to send. Free quotas and credits can change and are not guaranteed; check the providers' current terms and usage limits. Never put API keys in the React frontend or commit the `.env` file.

The default learning configuration uses LangChain's Ollama integration and a locally served model. It does not require a paid model API. Running a model still uses your computer's CPU/GPU, memory, storage and electricity; model licenses vary, so check the license before distributing or offering a service.

1. Install Ollama from https://ollama.com/ and start it. Download a model with `ollama pull llama3.1`. Choose a smaller compatible model and set `OLLAMA_MODEL` if your computer cannot run it.
2. Set `LLM_PROVIDER=ollama`, `OLLAMA_URL=http://localhost:11434` and `OLLAMA_MODEL=llama3.1` in the API environment. For Docker, the supplied compose file uses `host.docker.internal` to reach Ollama on the host.
3. Install `backend/requirements.txt` in your existing API virtual environment, start the database and API using the project's deployment instructions, and start the React application. The LangChain Ollama integration requires no LangSmith account.
4. Ask a question against an authorized data source. The model generates a plan; existing backend SQL validation and database permissions still apply. Models can generate incorrect SQL or interpretations, so verify results.

`ALLOW_DETERMINISTIC_LLM_FALLBACK` defaults to `false`: an unavailable model should not silently return an unrelated canned answer. Any existing environment file may override this default; set it explicitly to `false` for real use. The legacy fallback is for development only and must not be used to evaluate answer quality.

## Optional self-hosted tracing

Langfuse is optional and must be hosted separately. Follow the official self-hosting instructions at https://langfuse.com/self-hosting and verify the self-hosted version is compatible with the installed Python SDK. Create a project and API keys, then set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_BASE_URL` in the API environment. A container connecting to a Langfuse instance on the host needs a host-reachable URL, not `localhost`.

With no keys, tracing is disabled. Model name, provider and available token counts are sent when tracing is configured. Prompts and outputs are excluded by default; enable `LANGFUSE_CAPTURE_CONTENT=true` only after reviewing privacy and retention. `LOG_QUERY_CONTENT=true` separately enables question and SQL logging. Avoid both for sensitive data without appropriate controls. Token counts may not be available for every provider, and local model inference does not have an automatic per-token API cost.

The Administration > AI monitoring tab polls every 15 seconds and displays up to 100 observations from the past 24 hours, not complete totals. It uses the Langfuse v2 observations API (self-hosted Langfuse v4+) and requires SDK 4.7 or newer for the low-latency ingestion path. Only owner/admin users can access it. New observations are tagged with the workspace organization ID and checked again before they are returned; older untagged observations are excluded. Langfuse ingestion can still be delayed, so this is near-real-time polling rather than an incident alerting system. The dashboard does not expose prompts, responses, or raw errors.

## Authentication and production

Firebase Authentication is a hosted Google service, not a fully open-source self-hosted authentication stack. It is not configured by this change. The current backend has Supabase-compatible token verification and a development-only authentication mode; it is not a complete production login flow. For an open-source-first deployment, consider self-hosted Supabase Auth or another OIDC provider, then implement and test token validation, frontend login, tenant isolation and secure session handling before exposing the service publicly. See `docs/DEPLOYMENT.md` for current production limitations.
