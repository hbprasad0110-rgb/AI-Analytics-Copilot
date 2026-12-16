from __future__ import annotations

import json
import os

import psycopg2
from psycopg2.extras import RealDictCursor

from db import connection
from schema_discovery import discover_schema
from schema_index import build_schema_index, ordered_schema, rank_schema_tables

try:
    from cryptography.fernet import Fernet
except Exception:  # pragma: no cover
    Fernet = None


def _fernet():
    key = os.getenv("CREDENTIAL_ENCRYPTION_KEY")
    if not key or Fernet is None:
        return None
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_config(config: dict) -> str:
    payload = json.dumps(config).encode()
    fernet = _fernet()
    if not fernet:
        if os.getenv("ENV", "development").lower() == "production":
            raise RuntimeError("Credential encryption is not configured")
        return json.dumps({"plain": config})
    return fernet.encrypt(payload).decode()


def decrypt_config(encrypted: str) -> dict:
    fernet = _fernet()
    if encrypted.startswith("{"):
        data = json.loads(encrypted)
        return data.get("plain", data)
    if not fernet:
        raise ValueError("Credential encryption key is not configured")
    return json.loads(fernet.decrypt(encrypted.encode()).decode())


def test_connection(conn_config: dict) -> tuple[bool, str]:
    try:
        conn = psycopg2.connect(
            host=conn_config.get("host", "localhost"),
            port=int(conn_config.get("port", 5432)),
            dbname=conn_config.get("database") or conn_config.get("dbname"),
            user=conn_config.get("user"),
            password=conn_config.get("password"),
            connect_timeout=5,
        )
        conn.close()
        return True, ""
    except Exception as exc:
        return False, str(exc)


def _connect_postgres(conn_config: dict):
    return psycopg2.connect(
        host=conn_config.get("host", "localhost"),
        port=int(conn_config.get("port", 5432)),
        dbname=conn_config.get("database") or conn_config.get("dbname"),
        user=conn_config.get("user"),
        password=conn_config.get("password"),
        connect_timeout=5,
    )


def list_data_sources(org_id) -> list[dict]:
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                  ds.id,
                  ds.name,
                  ds.type,
                  ds.is_active,
                  ds.created_at,
                  sc.refreshed_at,
                  idx.indexed_at,
                  COALESCE((
                    SELECT COUNT(*)
                    FROM jsonb_object_keys(COALESCE(sc.tables, '{}'::jsonb))
                  ), 0) AS table_count
                FROM data_sources ds
                LEFT JOIN schema_cache sc ON sc.data_source_id = ds.id
                LEFT JOIN data_source_schema_index idx ON idx.data_source_id = ds.id
                WHERE ds.organization_id = %s
                ORDER BY ds.created_at DESC;
                """,
                (org_id,),
            )
            return cur.fetchall()


def get_data_source(ds_id, org_id) -> dict | None:
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, organization_id, name, type, connection_config, is_active, created_at
                FROM data_sources
                WHERE id = %s AND organization_id = %s AND is_active = TRUE
                LIMIT 1;
                """,
                (ds_id, org_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            stored = row["connection_config"] or {}
            encrypted = stored.get("encrypted") if isinstance(stored, dict) else None
            row["connection_config"] = decrypt_config(encrypted) if encrypted else {}
            return row


def create_data_source(org_id, name: str, type: str, conn_config: dict) -> dict:
    encrypted = encrypt_config(conn_config)
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO data_sources (organization_id, name, type, connection_config)
                VALUES (%s, %s, %s, %s::jsonb)
                RETURNING id, name, type, is_active, created_at;
                """,
                (org_id, name, type, json.dumps({"encrypted": encrypted})),
            )
            row = cur.fetchone()
        conn.commit()
    return row


def delete_data_source(ds_id, org_id) -> None:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE query_history SET data_source_id = NULL WHERE data_source_id = %s AND organization_id = %s;",
                (ds_id, org_id),
            )
            cur.execute("DELETE FROM data_sources WHERE id = %s AND organization_id = %s;", (ds_id, org_id))
        conn.commit()


def refresh_schema(ds_id, org_id) -> dict:
    source = get_data_source(ds_id, org_id)
    if not source:
        raise ValueError("Data source not found")
    if source["type"] != "postgres":
        raise ValueError("Only PostgreSQL schema refresh is supported")

    source_conn = _connect_postgres(source["connection_config"])
    try:
        schema = discover_schema(conn=source_conn, use_cache=False)
    finally:
        source_conn.close()

    columns = []
    for table, info in schema.get("tables", {}).items():
        for col in info.get("columns", []):
            columns.append({"table": table, **col})
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM schema_cache WHERE data_source_id = %s;", (ds_id,))
            cur.execute(
                """
                INSERT INTO schema_cache (data_source_id, tables, columns)
                SELECT id, %s::jsonb, %s::jsonb
                FROM data_sources
                WHERE id = %s AND organization_id = %s;
                """,
                (json.dumps(schema.get("tables", {})), json.dumps(columns), ds_id, org_id),
            )
            cur.execute(
                """
                INSERT INTO data_source_schema_index (data_source_id, index_data)
                SELECT id, %s::jsonb FROM data_sources
                WHERE id = %s AND organization_id = %s
                ON CONFLICT (data_source_id) DO UPDATE
                SET index_data = EXCLUDED.index_data, indexed_at = NOW();
                """,
                (json.dumps(build_schema_index(schema)), ds_id, org_id),
            )
        conn.commit()
    return schema


def discover_data_source_schema(ds_id, org_id) -> dict:
    source = get_data_source(ds_id, org_id)
    if not source:
        raise ValueError("Data source not found")
    if source["type"] != "postgres":
        raise ValueError("Only PostgreSQL data sources are supported")
    source_conn = _connect_postgres(source["connection_config"])
    try:
        return discover_schema(conn=source_conn, use_cache=False)
    finally:
        source_conn.close()


def get_indexed_schema(ds_id, org_id, question: str = "") -> tuple[dict, dict]:
    """Read cached metadata only after verifying the source belongs to the workspace."""
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT sc.tables, idx.index_data, idx.indexed_at
                FROM data_sources ds
                LEFT JOIN schema_cache sc ON sc.data_source_id = ds.id
                LEFT JOIN data_source_schema_index idx ON idx.data_source_id = ds.id
                WHERE ds.id = %s AND ds.organization_id = %s AND ds.is_active = TRUE
                ORDER BY sc.refreshed_at DESC NULLS LAST LIMIT 1;
                """,
                (ds_id, org_id),
            )
            row = cur.fetchone()
    if not row:
        raise ValueError("Data source not found")
    if row["tables"] is None or row["index_data"] is None:
        schema = refresh_schema(ds_id, org_id)
        index = build_schema_index(schema)
        indexed_at = None
    else:
        schema = {"tables": row["tables"]}
        index = row["index_data"]
        indexed_at = row["indexed_at"]
    order = rank_schema_tables(question, schema, index)
    return ordered_schema(schema, order), {"table_count": len(order), "indexed_at": indexed_at}


def run_data_source_sql(ds_id, org_id, sql: str, params=None) -> list[dict]:
    source = get_data_source(ds_id, org_id)
    if not source:
        raise ValueError("Data source not found")
    if source["type"] != "postgres":
        raise ValueError("Only PostgreSQL data sources are supported")
    source_conn = _connect_postgres(source["connection_config"])
    try:
        source_conn.set_session(readonly=True, autocommit=False)
        with source_conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SET LOCAL statement_timeout = '15s'")
            cur.execute(sql, params or [])
            return cur.fetchall()
    finally:
        source_conn.close()
