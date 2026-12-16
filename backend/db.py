import os
import json
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

_POOL = None

def get_conn():
    return _get_pool().getconn()


def release_conn(conn):
    _get_pool().putconn(conn)


def _get_pool():
    global _POOL
    if _POOL is None:
        _POOL = pool.SimpleConnectionPool(
            minconn=1,
            maxconn=int(os.getenv("DB_POOL_MAX", "10")),
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.getenv("DB_NAME", "copilot_db"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", ""),
        )
    return _POOL


@contextmanager
def connection():
    conn = get_conn()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        release_conn(conn)

def init_history_table():
    sql = """
    CREATE EXTENSION IF NOT EXISTS pgcrypto;

    CREATE TABLE IF NOT EXISTS organizations (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      name TEXT NOT NULL,
      plan TEXT NOT NULL DEFAULT 'free',
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS users (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      email TEXT NOT NULL UNIQUE,
      role TEXT NOT NULL CHECK (role IN ('owner','admin','analyst','viewer')),
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS data_sources (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      type TEXT NOT NULL CHECK (type IN ('postgres','mysql','sqlite','csv','bigquery','snowflake')),
      connection_config JSONB NOT NULL,
      is_active BOOLEAN DEFAULT TRUE,
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS schema_cache (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      data_source_id UUID NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
      tables JSONB NOT NULL,
      columns JSONB NOT NULL,
      refreshed_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS data_source_schema_index (
      data_source_id UUID PRIMARY KEY REFERENCES data_sources(id) ON DELETE CASCADE,
      index_data JSONB NOT NULL,
      indexed_at TIMESTAMP NOT NULL DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS query_history (
      id SERIAL PRIMARY KEY,
      created_at TIMESTAMP DEFAULT NOW(),
      question TEXT NOT NULL,
      sql TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS saved_reports (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      user_id UUID NOT NULL REFERENCES users(id),
      title TEXT NOT NULL,
      question TEXT NOT NULL,
      sql TEXT NOT NULL,
      chart_config JSONB,
      is_shared BOOLEAN DEFAULT FALSE,
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS dashboard_cards (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      saved_report_id UUID NOT NULL REFERENCES saved_reports(id) ON DELETE CASCADE,
      position INT DEFAULT 0,
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS semantic_metrics (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      expression TEXT NOT NULL,
      description TEXT,
      created_at TIMESTAMP DEFAULT NOW()
    );

    CREATE TABLE IF NOT EXISTS audit_logs (
      id SERIAL PRIMARY KEY,
      organization_id UUID REFERENCES organizations(id),
      user_id UUID REFERENCES users(id),
      action TEXT NOT NULL,
      metadata JSONB,
      created_at TIMESTAMP DEFAULT NOW()
    );

    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS organization_id UUID REFERENCES organizations(id);
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id);
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS data_source_id UUID REFERENCES data_sources(id);
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'success';
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS error_message TEXT;
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS model TEXT;
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS latency_ms INT;
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS token_count INT;
    ALTER TABLE query_history ADD COLUMN IF NOT EXISTS rag_docs_used TEXT[];

    CREATE INDEX IF NOT EXISTS idx_query_history_org ON query_history(organization_id, created_at DESC);
    CREATE INDEX IF NOT EXISTS idx_query_history_user ON query_history(user_id);
    CREATE INDEX IF NOT EXISTS idx_saved_reports_org ON saved_reports(organization_id);
    CREATE INDEX IF NOT EXISTS idx_data_sources_org ON data_sources(organization_id);
    CREATE INDEX IF NOT EXISTS idx_audit_logs_org ON audit_logs(organization_id, created_at DESC);
    """
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            _ensure_default_tenant(cur)
        conn.commit()


def _ensure_default_tenant(cur):
    cur.execute("SELECT id FROM organizations WHERE name = %s LIMIT 1;", ("Default Workspace",))
    org = cur.fetchone()
    if org:
        org_id = org[0]
    else:
        cur.execute("INSERT INTO organizations (name) VALUES (%s) RETURNING id;", ("Default Workspace",))
        org_id = cur.fetchone()[0]

    cur.execute("SELECT id FROM users WHERE email = %s LIMIT 1;", ("dev@example.com",))
    if not cur.fetchone():
        cur.execute(
            "INSERT INTO users (organization_id, email, role) VALUES (%s, %s, %s);",
            (org_id, "dev@example.com", "owner"),
        )


def get_default_user():
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT u.id AS user_id, u.organization_id, u.role, u.email
                FROM users u
                WHERE u.email = %s
                LIMIT 1;
                """,
                ("dev@example.com",),
            )
            return cur.fetchone()


def get_user_by_email(email: str):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT u.id AS user_id, u.organization_id, u.role, u.email
                FROM users u
                WHERE u.email = %s
                LIMIT 1;
                """,
                (email,),
            )
            return cur.fetchone()


def create_user(organization_id, email: str, role: str = "viewer"):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO users (organization_id, email, role)
                VALUES (%s, %s, %s)
                ON CONFLICT (email) DO NOTHING
                RETURNING id, organization_id, email, role, created_at;
                """,
                (organization_id, email, role),
            )
            row = cur.fetchone()
        conn.commit()
    return row


def update_user_role(organization_id, user_id: str, role: str):
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                UPDATE users
                SET role = %s
                WHERE id = %s AND organization_id = %s
                RETURNING id, organization_id, email, role, created_at;
                """,
                (role, user_id, organization_id),
            )
            row = cur.fetchone()
        conn.commit()
    return row


def delete_user(organization_id, user_id: str) -> None:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s AND organization_id = %s;", (user_id, organization_id))
        conn.commit()


def save_history(
    question: str,
    sql: str,
    organization_id=None,
    user_id=None,
    data_source_id=None,
    status: str = "success",
    error_message: str | None = None,
    model: str | None = None,
    latency_ms: int | None = None,
    token_count: int | None = None,
    rag_docs_used=None,
):
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO query_history (
                  organization_id, user_id, data_source_id, question, sql, status,
                  error_message, model, latency_ms, token_count, rag_docs_used
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    organization_id,
                    user_id,
                    data_source_id,
                    question,
                    sql,
                    status,
                    error_message,
                    model,
                    latency_ms,
                    token_count,
                    rag_docs_used or [],
                ),
            )
        conn.commit()


def list_history(limit: int = 50, organization_id=None, user_id=None):
    where = []
    params = []
    if organization_id:
        where.append("organization_id = %s")
        params.append(organization_id)
    if user_id:
        where.append("user_id = %s")
        params.append(user_id)
    where_sql = "WHERE " + " AND ".join(where) if where else ""

    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                f"""
                SELECT id, created_at, question, sql, status, error_message, model, latency_ms
                FROM query_history
                {where_sql}
                ORDER BY id DESC
                LIMIT %s;
                """,
                params + [limit],
            )
            return cur.fetchall()


def log_audit(organization_id, user_id, action: str, metadata: dict | None = None):
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit_logs (organization_id, user_id, action, metadata)
                VALUES (%s, %s, %s, %s::jsonb);
                """,
                (organization_id, user_id, action, json.dumps(metadata or {})),
            )
        conn.commit()

def run_sql(sql_text: str, params=None):
    params = params or []
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql_text, params)
            rows = cur.fetchall()
            return rows
