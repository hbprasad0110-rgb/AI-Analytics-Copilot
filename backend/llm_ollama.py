import os
import json
import re
import requests
from schema import SCHEMA_TEXT
from rag.retriever import retrieve_context
from observability import start_generation, finish_generation

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = [
    model.strip()
    for model in os.getenv("GEMINI_FALLBACK_MODELS", "").split(",")
    if model.strip()
]
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/")
NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
NVIDIA_MAX_TOKENS = int(os.getenv("NVIDIA_MAX_TOKENS", "4096"))
NVIDIA_REASONING_BUDGET = int(os.getenv("NVIDIA_REASONING_BUDGET", "1024"))
NVIDIA_ENABLE_THINKING = os.getenv("NVIDIA_ENABLE_THINKING", "true").lower() == "true"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini" if GEMINI_API_KEY else "ollama").lower()
ALLOW_OLLAMA_FALLBACK = os.getenv("ALLOW_OLLAMA_FALLBACK", "true").lower() == "true"
ALLOW_DETERMINISTIC_FALLBACK = os.getenv("ALLOW_DETERMINISTIC_LLM_FALLBACK", "false").lower() == "true"
MODEL = GEMINI_MODEL if LLM_PROVIDER == "gemini" else OLLAMA_MODEL


class ModelUnavailable(RuntimeError):
    """A configured model cannot currently serve requests."""

def _extract_json(text: str) -> dict:
    """
    Extract the first valid JSON object from model output.
    """
    if not text:
        raise ValueError("Empty LLM response")

    # Remove code fences if any
    cleaned = text.replace("```json", "").replace("```", "").strip()

    # Try direct parse
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    # Extract JSON object with regex (first {...})
    m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not m:
        raise ValueError(f"Could not find JSON in LLM output: {cleaned[:200]}")
    return json.loads(m.group(0))


def generate_plan(question: str, schema_text: str | None = None, rag_context: str | None = None) -> dict:
    rag_context = rag_context if rag_context is not None else retrieve_context(question, k=5)
    schema_text = schema_text or SCHEMA_TEXT
    prompt = f"""
You are an analytics copilot. Return ONLY strict JSON (no markdown, no explanation).

Rules:
- sql must be PostgreSQL SELECT only.
- Prefer LIMIT 200 unless top-N query.
- Use ONLY schema below.
- Use retrieved context as ground truth for metric definitions and joins.
- chart.type must be one of: bar, line, scatter, hist, none.
- chart.x and chart.y must be column names that exist in the query result.

Return JSON exactly with keys:
{{
  "sql": "...",
  "insights": ["...","..."],
  "chart": {{"type":"bar|line|scatter|hist|none","x":"col","y":"col","title":"..."}}
}}

Retrieved context:
{rag_context}

Schema:
{schema_text}

User question: {question}
""".strip()

    return _call_llm(prompt, trace_name="generate_plan", question=question)


def repair_sql(
    question: str,
    schema_text: str,
    failed_sql: str,
    error_message: str,
    rag_context: str,
) -> dict:
    prompt = f"""
You are an analytics copilot. The previous SQL query failed with an error.
Generate a corrected SQL query.

Original question: {question}

Failed SQL:
{failed_sql}

Execution error:
{error_message}

Schema:
{schema_text}

Context:
{rag_context}

Return ONLY strict JSON with keys: sql, insights, chart.
The repaired SQL must be valid PostgreSQL SELECT with a LIMIT clause.
""".strip()

    return _call_llm(prompt, trace_name="repair_sql", question=question)


def _call_llm(prompt: str, trace_name: str, question: str | None = None) -> dict:
    if LLM_PROVIDER == "gemini":
        if not GEMINI_API_KEY:
            raise ModelUnavailable("Gemini API key is not configured")
        try:
            return _call_gemini(prompt, trace_name)
        except ModelUnavailable:
            if NVIDIA_API_KEY:
                try:
                    return _call_nvidia(prompt, trace_name)
                except ModelUnavailable:
                    if not ALLOW_OLLAMA_FALLBACK:
                        raise
            elif not ALLOW_OLLAMA_FALLBACK:
                raise
    elif LLM_PROVIDER == "nvidia":
        return _call_nvidia(prompt, trace_name)
    elif LLM_PROVIDER != "ollama":
        raise ModelUnavailable("Unsupported model provider")
    try:
        return _call_ollama(prompt, trace_name=trace_name)
    except Exception as exc:
        if not _can_use_deterministic_fallback():
            raise ModelUnavailable("Local model is unavailable") from exc
        return {**_deterministic_plan(question or prompt, prompt), "_model": "development-fallback"}


def _can_use_deterministic_fallback() -> bool:
    return ALLOW_DETERMINISTIC_FALLBACK and os.getenv("ENV", "development") != "production"


def _deterministic_plan(question: str, prompt: str = "") -> dict:
    normalized = question.lower()
    if "Database schema (DuckDB)" in prompt and "Table: uploaded_data" in prompt:
        if "month" in normalized or "trend" in normalized or "revenue" in normalized:
            return {
                "sql": """
                SELECT month, SUM(revenue) AS revenue
                FROM uploaded_data
                GROUP BY month
                ORDER BY month
                LIMIT 200;
                """,
                "insights": ["Uploaded revenue is aggregated by month.", "This is a local fallback answer for file analysis."],
                "chart": {"type": "bar", "x": "month", "y": "revenue", "title": "Uploaded Revenue by Month"},
            }
        return {
            "sql": "SELECT * FROM uploaded_data LIMIT 200;",
            "insights": ["Showing rows from the uploaded file."],
            "chart": {"type": "none", "x": "", "y": "", "title": "Uploaded Data"},
        }
    if "status" in normalized and "order" in normalized:
        return {
            "sql": """
            SELECT status, COUNT(*) AS orders
            FROM orders
            GROUP BY status
            ORDER BY orders DESC
            LIMIT 200;
            """,
            "insights": ["Orders are grouped by fulfillment status.", "Use this to spot operational bottlenecks."],
            "chart": {"type": "bar", "x": "status", "y": "orders", "title": "Orders by Status"},
        }
    if "customer" in normalized and ("spend" in normalized or "revenue" in normalized):
        return {
            "sql": """
            SELECT c.name AS customer, SUM(oi.quantity * oi.price) AS revenue
            FROM customers c
            JOIN orders o ON o.customer_id = c.id
            JOIN order_items oi ON oi.order_id = o.id
            GROUP BY c.name
            ORDER BY revenue DESC
            LIMIT 10;
            """,
            "insights": ["Customers are ranked by total purchase value.", "The top rows identify high-value accounts."],
            "chart": {"type": "bar", "x": "customer", "y": "revenue", "title": "Top Customers by Revenue"},
        }
    if "month" in normalized or "trend" in normalized or "over time" in normalized:
        return {
            "sql": """
            SELECT DATE_TRUNC('month', o.created_at)::date AS month, SUM(oi.quantity * oi.price) AS revenue
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            GROUP BY month
            ORDER BY month
            LIMIT 200;
            """,
            "insights": ["Revenue is aggregated by month.", "This view highlights directional sales trends."],
            "chart": {"type": "line", "x": "month", "y": "revenue", "title": "Revenue Trend"},
        }
    return {
        "sql": """
        SELECT oi.product, SUM(oi.quantity * oi.price) AS revenue
        FROM order_items oi
        GROUP BY oi.product
        ORDER BY revenue DESC
        LIMIT 5;
        """,
        "insights": ["Products are ranked by gross revenue.", "Use this as a safe local fallback answer."],
        "chart": {"type": "bar", "x": "product", "y": "revenue", "title": "Top Products by Revenue"},
    }


def _call_gemini(prompt: str, trace_name: str) -> dict:
    last_error: Exception | None = None
    for model in [GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]:
        try:
            return _call_gemini_model(prompt, trace_name, model)
        except ModelUnavailable as exc:
            last_error = exc
    raise ModelUnavailable("All configured Gemini models are unavailable") from last_error


def _call_gemini_model(prompt: str, trace_name: str, model: str) -> dict:
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    trace = start_generation(trace_name, model, "gemini", prompt)
    try:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            response = requests.post(endpoint, params={"key": GEMINI_API_KEY}, json=payload, timeout=180)
        except requests.RequestException as exc:
            raise ModelUnavailable("Gemini is unavailable") from exc
        if not response.ok:
            if response.status_code in {404, 408, 429} or response.status_code >= 500:
                raise ModelUnavailable(f"Gemini unavailable (HTTP {response.status_code})")
            raise RuntimeError(f"Gemini request rejected (HTTP {response.status_code})")
        data = response.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        plan = _extract_json("".join(part.get("text", "") for part in parts))
        plan["_model"] = model
        counts = data.get("usageMetadata", {})
        usage = {key: counts[source] for key, source in (("input", "promptTokenCount"), ("output", "candidatesTokenCount")) if source in counts}
        finish_generation(trace, output=plan, usage=usage)
        return plan
    except Exception:
        finish_generation(trace, error=True)
        raise


def _call_nvidia(prompt: str, trace_name: str) -> dict:
    if not NVIDIA_API_KEY:
        raise ModelUnavailable("NVIDIA API key is not configured")
    trace = start_generation(trace_name, NVIDIA_MODEL, "nvidia", prompt)
    body = {"model": NVIDIA_MODEL, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1, "top_p": 0.95, "max_tokens": NVIDIA_MAX_TOKENS,
            "stream": False, "chat_template_kwargs": {"enable_thinking": NVIDIA_ENABLE_THINKING}}
    if NVIDIA_ENABLE_THINKING:
        body["reasoning_budget"] = NVIDIA_REASONING_BUDGET
    try:
        try:
            response = requests.post(f"{NVIDIA_BASE_URL}/chat/completions",
                                     headers={"Authorization": f"Bearer {NVIDIA_API_KEY}"},
                                     json=body, timeout=180)
        except requests.RequestException as exc:
            raise ModelUnavailable("NVIDIA model is unavailable") from exc
        if not response.ok:
            if response.status_code in {408, 429} or response.status_code >= 500:
                raise ModelUnavailable(f"NVIDIA unavailable (HTTP {response.status_code})")
            raise RuntimeError(f"NVIDIA request rejected (HTTP {response.status_code})")
        data = response.json()
        choices = data.get("choices") or []
        if not choices or choices[0].get("finish_reason") == "length":
            raise ModelUnavailable("NVIDIA response was empty or exceeded its token budget")
        plan = _extract_json(choices[0].get("message", {}).get("content") or "")
        plan["_model"] = NVIDIA_MODEL
        counts = data.get("usage") or {}
        usage = {key: counts[source] for key, source in (("input", "prompt_tokens"), ("output", "completion_tokens")) if source in counts}
        finish_generation(trace, output=plan, usage=usage)
        return plan
    except Exception:
        finish_generation(trace, error=True)
        raise


def _call_ollama(prompt: str, trace_name: str) -> dict:
    trace = start_generation(trace_name, OLLAMA_MODEL, "ollama", prompt)
    try:
        from langchain_ollama import ChatOllama

        model = ChatOllama(model=OLLAMA_MODEL, base_url=OLLAMA_URL, temperature=0.1, format="json")
        response = model.invoke(prompt)
        plan = _extract_json(response.content)
        plan["_model"] = OLLAMA_MODEL
        counts = response.usage_metadata or {}
        usage = {key: counts[source] for key, source in (("input", "input_tokens"), ("output", "output_tokens")) if source in counts}
        finish_generation(trace, output=plan, usage=usage)
        return plan
    except Exception:
        finish_generation(trace, error=True)
        raise
