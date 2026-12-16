from __future__ import annotations

import json
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from psycopg2.extras import RealDictCursor

import env_config  # noqa: F401 - load environment before provider modules
from auth import get_current_user, require_role
from data_source_service import (
    create_data_source,
    delete_data_source,
    discover_data_source_schema,
    get_indexed_schema,
    list_data_sources,
    refresh_schema,
    run_data_source_sql,
    test_connection,
)
from db import connection, create_user, delete_user, init_history_table, list_history, log_audit, run_sql, save_history, update_user_role
from llm_ollama import MODEL, ModelUnavailable, generate_plan, repair_sql
from observability import init_sentry, log_query_event, organization_context
from monitoring import get_langfuse_monitoring
from rag.retriever import retrieve_context
from schema_discovery import discover_schema, get_allowed_tables, schema_to_prompt_text
from semantic_metrics import create_metric, delete_metric, list_metrics, metrics_to_prompt_text
from sql_validator import validate_sql
from upload_service import create_upload_session, get_upload_session, query_upload_session

try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.middleware import SlowAPIMiddleware
    from slowapi.util import get_remote_address
except Exception:  # pragma: no cover - optional local dependency
    Limiter = None
    RateLimitExceeded = None
    SlowAPIMiddleware = None
    get_remote_address = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_sentry()
    init_history_table()
    yield


app = FastAPI(title="AI Analytics Copilot", lifespan=lifespan)


@app.exception_handler(ModelUnavailable)
async def model_unavailable_handler(request: Request, exc: ModelUnavailable):
    return JSONResponse(status_code=503, content={"detail": str(exc)})

cors_origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "*").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

limiter = Limiter(key_func=get_remote_address) if Limiter else None
if limiter:
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return Response(
            content='{"detail":"Rate limit exceeded"}',
            status_code=429,
            media_type="application/json",
            headers={"Retry-After": "60"},
        )


class AskRequest(BaseModel):
    question: str
    data_source_id: str | None = None


class DataSourceCreateRequest(BaseModel):
    name: str
    type: str = "postgres"
    connection_config: dict[str, Any]


class DataSourceTestRequest(BaseModel):
    connection_config: dict[str, Any]


class ReportCreateRequest(BaseModel):
    title: str
    question: str
    sql: str
    chart_config: dict[str, Any] | None = None
    is_shared: bool = False


class ReportShareRequest(BaseModel):
    is_shared: bool


class DashboardCardCreateRequest(BaseModel):
    saved_report_id: str
    position: int = 0


class SemanticMetricCreateRequest(BaseModel):
    name: str
    expression: str
    description: str | None = None


class UserInviteRequest(BaseModel):
    email: str
    role: str = "viewer"


class UserRoleRequest(BaseModel):
    role: str


def rate_limit(limit: str):
    def decorator(func):
        return limiter.limit(limit)(func) if limiter else func

    return decorator


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}


@app.get("/schema")
def get_schema(user: dict = Depends(get_current_user)):
    _require_demo_database()
    schema = discover_schema()
    return {"schema": schema, "prompt_text": schema_to_prompt_text(schema)}


@app.post("/ask")
@rate_limit("30/minute")
def ask(request: Request, req: AskRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    with organization_context(user["organization_id"]):
        return _answer_question(req.question, user, data_source_id=req.data_source_id)


def _answer_question(question: str, user: dict, data_source_id: str | None = None):
    started = time.perf_counter()
    q = question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question is empty")

    if data_source_id:
        try:
            schema, _ = get_indexed_schema(data_source_id, user["organization_id"], q)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    else:
        if os.getenv("ENV", "development").lower() == "production":
            raise HTTPException(status_code=503, detail="Select an isolated data source for production queries")
        schema = discover_schema()
    schema_text = schema_to_prompt_text(schema)
    metric_text = metrics_to_prompt_text(user["organization_id"])
    if metric_text:
        schema_text = f"{schema_text}\n\n{metric_text}"
    allowed_tables = get_allowed_tables(schema)
    # Shared example documents are not tenant-specific and should not guide external sources.
    rag_context = "" if data_source_id else retrieve_context(q, k=5)
    plan = generate_plan(q, schema_text=schema_text, rag_context=rag_context)
    sql = _validate_and_normalize_sql(plan.get("sql") or "", allowed_tables)

    status = "success"
    error_message = None
    try:
        rows = _execute_sql(sql, user, data_source_id=data_source_id)
    except Exception as exec_err:
        repair_plan = repair_sql(q, schema_text, sql, str(exec_err), rag_context)
        repaired_sql = _validate_and_normalize_sql(repair_plan.get("sql") or "", allowed_tables)
        try:
            rows = _execute_sql(repaired_sql, user, data_source_id=data_source_id)
            plan = repair_plan
            sql = repaired_sql
            status = "repaired"
        except Exception as final_err:
            status = "error"
            error_message = str(final_err)
            latency_ms = int((time.perf_counter() - started) * 1000)
            save_history(
                q,
                sql,
                organization_id=user["organization_id"],
                user_id=user["user_id"],
                data_source_id=data_source_id,
                status=status,
                error_message=error_message,
                model=repair_plan.get("_model", MODEL),
                latency_ms=latency_ms,
            )
            raise HTTPException(status_code=500, detail=f"Query failed after repair: {final_err}") from final_err

    latency_ms = int((time.perf_counter() - started) * 1000)
    save_history(
        q,
        sql,
        organization_id=user["organization_id"],
        user_id=user["user_id"],
        data_source_id=data_source_id,
        status=status,
        error_message=error_message,
        model=plan.get("_model", MODEL),
        latency_ms=latency_ms,
    )
    log_query_event(q, sql, status, latency_ms, plan.get("_model", MODEL), user["organization_id"], user["user_id"])
    insights = plan.get("insights") or []
    if not isinstance(insights, list):
        insights = [str(insights)]
    return {
        "question": q,
        "sql": sql,
        "status": status,
        "data": rows,
        "insights": insights,
        "chart": _validate_chart(plan.get("chart", {}), rows),
    }


@app.get("/history")
def history(limit: int = 50, user: dict = Depends(get_current_user)):
    user_filter = None if user["role"] in {"owner", "admin"} else user["user_id"]
    return {"items": list_history(limit=limit, organization_id=user["organization_id"], user_id=user_filter)}


@app.get("/dashboard/kpis")
def dashboard_kpis(
    start: str | None = Query(None, description="YYYY-MM-DD"),
    end: str | None = Query(None, description="YYYY-MM-DD"),
    status: str = Query("all", description="order status or 'all'"),
    user: dict = Depends(get_current_user),
):
    _require_demo_database()
    where_sql, params = _order_filters(start, end, status, table_alias=None)
    orders = run_sql(f"SELECT COUNT(*)::int AS value FROM orders {where_sql};", params)[0]["value"]
    revenue = run_sql(f"SELECT COALESCE(SUM(amount),0) AS value FROM orders {where_sql};", params)[0]["value"]
    aov = run_sql(f"SELECT COALESCE(AVG(amount),0) AS value FROM orders {where_sql};", params)[0]["value"]

    join_where, join_params = _order_filters(start, end, status, table_alias="o")
    top = run_sql(
        f"""
        SELECT oi.product, SUM(oi.quantity*oi.price) AS revenue
        FROM order_items oi
        JOIN orders o ON o.order_id = oi.order_id
        {join_where}
        GROUP BY oi.product
        ORDER BY revenue DESC
        LIMIT 1;
        """,
        join_params,
    )
    return {"orders": orders, "revenue": float(revenue), "aov": float(aov), "top_product": top[0]["product"] if top else ""}


@app.get("/dashboard/revenue_trend")
def revenue_trend(
    start: str | None = Query(None, description="YYYY-MM-DD"),
    end: str | None = Query(None, description="YYYY-MM-DD"),
    status: str = Query("all", description="order status or 'all'"),
    user: dict = Depends(get_current_user),
):
    _require_demo_database()
    where_sql, params = _order_filters(start, end, status, table_alias=None)
    return {
        "data": run_sql(
            f"""
            SELECT created_at::date AS day, SUM(amount) AS revenue
            FROM orders
            {where_sql}
            GROUP BY day
            ORDER BY day
            LIMIT 400;
            """,
            params,
        )
    }


@app.get("/dashboard/top_products")
def top_products(
    start: str | None = Query(None),
    end: str | None = Query(None),
    status: str = Query("all"),
    limit: int = Query(10, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    _require_demo_database()
    where_sql, params = _order_filters(start, end, status, table_alias="o")
    return {
        "data": run_sql(
            f"""
            SELECT oi.product,
                   SUM(oi.quantity) AS units,
                   SUM(oi.quantity*oi.price) AS revenue
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            {where_sql}
            GROUP BY oi.product
            ORDER BY revenue DESC
            LIMIT %s;
            """,
            params + [limit],
        )
    }


@app.get("/data-sources")
def get_data_sources(user: dict = Depends(get_current_user)):
    return {"items": list_data_sources(user["organization_id"])}


@app.post("/data-sources")
def post_data_source(req: DataSourceCreateRequest, user: dict = Depends(require_role("owner", "admin"))):
    if req.type != "postgres":
        raise HTTPException(status_code=400, detail="Only PostgreSQL connections are currently supported")
    ok, message = test_connection(req.connection_config)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Connection failed: {message}")
    source = create_data_source(user["organization_id"], req.name, req.type, req.connection_config)
    log_audit(user["organization_id"], user["user_id"], "data_source.created", {"id": str(source["id"]), "name": req.name})
    return source


@app.post("/data-sources/test")
def post_data_source_test(req: DataSourceTestRequest, user: dict = Depends(require_role("owner", "admin"))):
    ok, message = test_connection(req.connection_config)
    return {"success": ok, "error_message": message}


@app.delete("/data-sources/{ds_id}")
def remove_data_source(ds_id: str, user: dict = Depends(require_role("owner", "admin"))):
    delete_data_source(ds_id, user["organization_id"])
    log_audit(user["organization_id"], user["user_id"], "data_source.deleted", {"id": ds_id})
    return {"status": "deleted"}


@app.post("/data-sources/{ds_id}/refresh-schema")
def refresh_data_source_schema(ds_id: str, user: dict = Depends(require_role("owner", "admin"))):
    try:
        schema = refresh_schema(ds_id, user["organization_id"])
        log_audit(user["organization_id"], user["user_id"], "data_source.schema_refreshed", {"id": ds_id})
        return {"schema": schema}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/data-sources/{ds_id}/schema")
def get_data_source_schema(ds_id: str, user: dict = Depends(get_current_user)):
    try:
        schema, metadata = get_indexed_schema(ds_id, user["organization_id"])
        return {"schema": schema, "index": metadata}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/semantic-metrics")
def get_semantic_metrics(user: dict = Depends(get_current_user)):
    return {"items": list_metrics(user["organization_id"])}


@app.get("/metrics")
def get_metrics_alias(user: dict = Depends(get_current_user)):
    return get_semantic_metrics(user)


@app.post("/semantic-metrics")
def post_semantic_metric(req: SemanticMetricCreateRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    metric = create_metric(user["organization_id"], req.name, req.expression, req.description)
    log_audit(user["organization_id"], user["user_id"], "semantic_metric.created", {"id": str(metric["id"]), "name": req.name})
    return metric


@app.post("/metrics")
def post_metric_alias(req: SemanticMetricCreateRequest, user: dict = Depends(require_role("owner", "admin"))):
    return post_semantic_metric(req, user)


@app.delete("/semantic-metrics/{metric_id}")
def remove_semantic_metric(metric_id: str, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    delete_metric(user["organization_id"], metric_id)
    log_audit(user["organization_id"], user["user_id"], "semantic_metric.deleted", {"id": metric_id})
    return {"status": "deleted"}


@app.delete("/metrics/{metric_id}")
def delete_metric_alias(metric_id: str, user: dict = Depends(require_role("owner", "admin"))):
    return remove_semantic_metric(metric_id, user)


@app.post("/reports")
def create_report(req: ReportCreateRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    if os.getenv("ENV", "development").lower() == "production":
        raise HTTPException(status_code=503, detail="Saved reports are unavailable until source isolation is configured")
    schema = discover_schema()
    safe, message = validate_sql(req.sql, get_allowed_tables(schema))
    if not safe:
        raise HTTPException(status_code=400, detail=f"Unsafe SQL: {message}")
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO saved_reports (organization_id, user_id, title, question, sql, chart_config, is_shared)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                RETURNING *;
                """,
                (
                    user["organization_id"],
                    user["user_id"],
                    req.title,
                    req.question,
                    req.sql,
                    json.dumps(req.chart_config or {}),
                    req.is_shared,
                ),
            )
            row = cur.fetchone()
        conn.commit()
    log_audit(user["organization_id"], user["user_id"], "report.created", {"id": str(row["id"]), "title": req.title})
    return row


@app.get("/reports")
def list_reports(user: dict = Depends(get_current_user)):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT *
                FROM saved_reports
                WHERE organization_id = %s
                  AND (%s IN ('owner','admin') OR user_id = %s OR is_shared = TRUE)
                ORDER BY created_at DESC
                LIMIT 50;
                """,
                (user["organization_id"], user["role"], user["user_id"]),
            )
            return {"items": cur.fetchall()}


@app.patch("/reports/{report_id}/share")
def share_report(report_id: str, req: ReportShareRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                UPDATE saved_reports
                SET is_shared = %s
                WHERE id = %s AND organization_id = %s
                  AND (user_id = %s OR %s IN ('owner','admin'))
                RETURNING *;
                """,
                (req.is_shared, report_id, user["organization_id"], user["user_id"], user["role"]),
            )
            row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found")
    log_audit(user["organization_id"], user["user_id"], "report.shared", {"id": report_id, "is_shared": req.is_shared})
    return row


@app.delete("/reports/{report_id}")
def delete_report(report_id: str, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM saved_reports
                WHERE id = %s AND organization_id = %s
                  AND (user_id = %s OR %s IN ('owner','admin'));
                """,
                (report_id, user["organization_id"], user["user_id"], user["role"]),
            )
        conn.commit()
    log_audit(user["organization_id"], user["user_id"], "report.deleted", {"id": report_id})
    return {"status": "deleted"}


@app.post("/dashboard/cards")
def create_dashboard_card(req: DashboardCardCreateRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO dashboard_cards (organization_id, saved_report_id, position)
                SELECT %s, id, %s
                FROM saved_reports
                WHERE id = %s AND organization_id = %s
                  AND (user_id = %s OR is_shared = TRUE OR %s IN ('owner','admin'))
                RETURNING *;
                """,
                (user["organization_id"], req.position, req.saved_report_id, user["organization_id"], user["user_id"], user["role"]),
            )
            row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found")
    log_audit(user["organization_id"], user["user_id"], "dashboard_card.created", {"id": str(row["id"])})
    return row


@app.get("/dashboard/cards")
def get_dashboard_cards(user: dict = Depends(get_current_user)):
    if os.getenv("ENV", "development").lower() == "production":
        raise HTTPException(status_code=503, detail="Dashboard cards are unavailable until source isolation is configured")
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT dc.id AS card_id, dc.position, sr.*
                FROM dashboard_cards dc
                JOIN saved_reports sr ON sr.id = dc.saved_report_id
                WHERE dc.organization_id = %s
                ORDER BY dc.position, dc.created_at DESC;
                """,
                (user["organization_id"],),
            )
            cards = cur.fetchall()
    for card in cards:
        try:
            card["data"] = run_sql(card["sql"])
        except Exception as exc:
            card["data"] = []
            card["error_message"] = str(exc)
    return {"items": cards}


@app.delete("/dashboard/cards/{card_id}")
def delete_dashboard_card(card_id: str, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM dashboard_cards WHERE id = %s AND organization_id = %s;", (card_id, user["organization_id"]))
        conn.commit()
    log_audit(user["organization_id"], user["user_id"], "dashboard_card.deleted", {"id": card_id})
    return {"status": "deleted"}


@app.post("/upload")
async def upload_file(file: UploadFile = File(...), user: dict = Depends(require_role("owner", "admin", "analyst"))):
    content = await file.read()
    try:
        return create_upload_session(content, file.filename or "upload.csv", user["organization_id"], user["user_id"])
    except ValueError as exc:
        status_code = 413 if "50 MB" in str(exc) else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@app.post("/upload/{session_id}/ask")
def ask_upload(session_id: str, req: AskRequest, user: dict = Depends(require_role("owner", "admin", "analyst"))):
    session = get_upload_session(session_id)
    if not session or session["org_id"] != str(user["organization_id"]) or session["user_id"] != str(user["user_id"]):
        raise HTTPException(status_code=404, detail="Upload session not found")
    with organization_context(user["organization_id"]):
        plan = generate_plan(req.question, schema_text=session["schema_text"], rag_context="")
    sql = _validate_and_normalize_sql(plan.get("sql") or "", {"uploaded_data"})
    try:
        rows = query_upload_session(session_id, sql)
    except Exception as exc:
        repair_plan = repair_sql(req.question, session["schema_text"], sql, str(exc), "")
        sql = _validate_and_normalize_sql(repair_plan.get("sql") or "", {"uploaded_data"})
        rows = query_upload_session(session_id, sql)
        plan = repair_plan
    return {
        "question": req.question,
        "sql": sql,
        "status": "success",
        "data": rows,
        "insights": plan.get("insights") or [],
        "chart": _validate_chart(plan.get("chart", {}), rows),
    }


@app.get("/admin/monitoring")
def admin_monitoring(user: dict = Depends(require_role("owner", "admin"))):
    return get_langfuse_monitoring(user["organization_id"])


@app.get("/admin/metrics")
def admin_metrics(user: dict = Depends(require_role("owner", "admin"))):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT COUNT(*)::int AS total_queries_today
                FROM query_history
                WHERE organization_id = %s AND created_at::date = CURRENT_DATE;
                """,
                (user["organization_id"],),
            )
            total_today = cur.fetchone()["total_queries_today"]
            cur.execute(
                """
                SELECT
                  COALESCE(100.0 * AVG(CASE WHEN status IN ('success','repaired') THEN 1 ELSE 0 END), 0) AS success_rate_7d,
                  COALESCE(AVG(latency_ms), 0)::int AS avg_latency_ms_7d
                FROM query_history
                WHERE organization_id = %s AND created_at >= NOW() - INTERVAL '7 days';
                """,
                (user["organization_id"],),
            )
            rates = cur.fetchone()
            cur.execute(
                """
                SELECT question, COUNT(*)::int AS count
                FROM query_history
                WHERE organization_id = %s
                GROUP BY question
                ORDER BY count DESC
                LIMIT 5;
                """,
                (user["organization_id"],),
            )
            questions = cur.fetchall()
            cur.execute(
                """
                SELECT COALESCE(model, 'unknown') AS model, COUNT(*)::int AS count
                FROM query_history
                WHERE organization_id = %s
                GROUP BY model
                ORDER BY count DESC
                LIMIT 3;
                """,
                (user["organization_id"],),
            )
            models = cur.fetchall()
    return {
        "total_queries_today": total_today,
        "success_rate_7d": float(rates["success_rate_7d"]),
        "avg_latency_ms_7d": rates["avg_latency_ms_7d"],
        "top_5_questions": questions,
        "top_3_models_used": models,
    }


@app.get("/admin/workspace")
def admin_workspace(user: dict = Depends(require_role("owner", "admin"))):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name, plan, created_at FROM organizations WHERE id = %s;", (user["organization_id"],))
            organization = cur.fetchone()
            cur.execute(
                """
                SELECT id, email, role, created_at
                FROM users
                WHERE organization_id = %s
                ORDER BY created_at DESC;
                """,
                (user["organization_id"],),
            )
            users = cur.fetchall()
            cur.execute(
                """
                SELECT id, action, metadata, created_at
                FROM audit_logs
                WHERE organization_id = %s
                ORDER BY created_at DESC
                LIMIT 100;
                """,
                (user["organization_id"],),
            )
            audit_logs = cur.fetchall()
    return {"organization": organization, "users": users, "audit_logs": audit_logs}


@app.get("/admin/system-health")
def admin_system_health(user: dict = Depends(require_role("owner", "admin"))):
    checks = []
    try:
        run_sql("SELECT 1 AS ok;")
        checks.append({"service": "database", "status": "ok"})
    except Exception as exc:
        checks.append({"service": "database", "status": "error", "message": str(exc)})

    try:
        import requests

        response = requests.get(f"{os.getenv('OLLAMA_URL', 'http://localhost:11434').rstrip('/')}/api/tags", timeout=5)
        checks.append({"service": "llm_api", "status": "ok" if response.ok else "error", "status_code": response.status_code})
    except Exception as exc:
        checks.append({"service": "llm_api", "status": "error", "message": str(exc)})

    chroma_path = Path(__file__).resolve().parent / "rag" / "chroma_db"
    checks.append({"service": "chromadb", "status": "ok" if chroma_path.exists() else "error", "path": str(chroma_path)})
    checks.append({"service": "backend", "status": "ok"})
    return {"checks": checks}


@app.post("/admin/users/invite")
def invite_user(req: UserInviteRequest, user: dict = Depends(require_role("owner", "admin"))):
    if req.role not in {"owner", "admin", "analyst", "viewer"}:
        raise HTTPException(status_code=400, detail="Invalid role")
    invited = create_user(user["organization_id"], req.email, req.role)
    if not invited:
        raise HTTPException(status_code=409, detail="User already belongs to a workspace")
    _send_supabase_invite_if_configured(req.email)
    log_audit(user["organization_id"], user["user_id"], "user.invited", {"email": req.email, "role": req.role})
    return invited


@app.patch("/admin/users/{target_user_id}/role")
def change_user_role(target_user_id: str, req: UserRoleRequest, user: dict = Depends(require_role("owner", "admin"))):
    if req.role not in {"owner", "admin", "analyst", "viewer"}:
        raise HTTPException(status_code=400, detail="Invalid role")
    updated = update_user_role(user["organization_id"], target_user_id, req.role)
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")
    log_audit(user["organization_id"], user["user_id"], "user.role_changed", {"id": target_user_id, "role": req.role})
    return updated


@app.delete("/admin/users/{target_user_id}")
def remove_user(target_user_id: str, user: dict = Depends(require_role("owner", "admin"))):
    if str(target_user_id) == str(user["user_id"]):
        raise HTTPException(status_code=400, detail="You cannot remove yourself")
    delete_user(user["organization_id"], target_user_id)
    log_audit(user["organization_id"], user["user_id"], "user.removed", {"id": target_user_id})
    return {"status": "deleted"}


def _require_demo_database():
    if os.getenv("ENV", "development").lower() == "production":
        raise HTTPException(status_code=503, detail="Default demo database is unavailable in production")


def _validate_and_normalize_sql(sql: str, allowed_tables: set[str]) -> str:
    sql = sql.strip()
    is_safe, validation_error = validate_sql(sql, allowed_tables)
    if not is_safe:
        raise HTTPException(status_code=400, detail=f"Unsafe SQL: {validation_error}")
    return _ensure_limit(sql)


def _execute_sql(sql: str, user: dict, data_source_id: str | None = None):
    if data_source_id:
        try:
            return run_data_source_sql(data_source_id, user["organization_id"], sql)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    return run_sql(sql)


def _send_supabase_invite_if_configured(email: str):
    url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not service_key:
        return
    import requests

    response = requests.post(
        f"{url.rstrip('/')}/auth/v1/invite",
        headers={"apikey": service_key, "Authorization": f"Bearer {service_key}", "Content-Type": "application/json"},
        json={"email": email},
        timeout=30,
    )
    response.raise_for_status()


def _ensure_limit(sql: str, default_limit: int = 200) -> str:
    s = sql.strip().rstrip(";")
    if re.search(r"\blimit\b", s, re.IGNORECASE):
        return s + ";"
    return f"{s} LIMIT {default_limit};"


def _validate_chart(chart: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"type": "none", "x": "", "y": "", "title": "No data"}
    cols = set(rows[0].keys())
    ctype = (chart.get("type") or "none").lower()
    if ctype not in {"bar", "line", "scatter", "hist", "none"}:
        ctype = "none"
    x = chart.get("x", "")
    y = chart.get("y", "")
    title = chart.get("title", "Chart")
    if ctype == "hist":
        return {"type": ctype if x in cols else "none", "x": x if x in cols else "", "y": "", "title": title}
    if ctype != "none" and (x not in cols or y not in cols):
        ctype = "none"
    return {"type": ctype, "x": x if ctype != "none" else "", "y": y if ctype != "none" else "", "title": title}


def _order_filters(start, end, status, table_alias: str | None):
    prefix = f"{table_alias}." if table_alias else ""
    where = []
    params = []
    if start:
        where.append(f"{prefix}created_at::date >= %s")
        params.append(start)
    if end:
        where.append(f"{prefix}created_at::date <= %s")
        params.append(end)
    if status and status.lower() != "all":
        where.append(f"{prefix}status = %s")
        params.append(status)
    return ("WHERE " + " AND ".join(where)) if where else "", params
