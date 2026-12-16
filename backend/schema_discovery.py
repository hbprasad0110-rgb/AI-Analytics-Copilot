from __future__ import annotations

import time
from typing import Any

from db import connection


SCHEMA_QUERY = """
SELECT
  t.table_name,
  c.column_name,
  c.data_type,
  c.is_nullable,
  tc.constraint_type
FROM information_schema.tables t
JOIN information_schema.columns c
  ON c.table_name = t.table_name AND c.table_schema = t.table_schema
LEFT JOIN information_schema.key_column_usage kcu
  ON kcu.column_name = c.column_name
  AND kcu.table_name = t.table_name
  AND kcu.table_schema = t.table_schema
LEFT JOIN information_schema.table_constraints tc
  ON tc.constraint_name = kcu.constraint_name
  AND tc.table_schema = kcu.table_schema
WHERE t.table_schema = 'public'
  AND t.table_type = 'BASE TABLE'
ORDER BY t.table_name, c.ordinal_position;
"""

_CACHE: dict[str, Any] = {"expires_at": 0, "schema": None}
TTL_SECONDS = 300


def discover_schema(conn=None, use_cache: bool = True) -> dict:
    now = time.time()
    if conn is None and use_cache and _CACHE["schema"] and _CACHE["expires_at"] > now:
        return _CACHE["schema"]

    result = {"tables": {}}
    owns_conn = conn is None
    if owns_conn:
        ctx = connection()
        conn = ctx.__enter__()
    else:
        ctx = None

    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_QUERY)
            for row in cur.fetchall():
                table = row[0]
                result["tables"].setdefault(table, {"columns": []})
                result["tables"][table]["columns"].append(
                    {
                        "name": row[1],
                        "type": row[2],
                        "nullable": row[3] == "YES",
                        "pk": row[4] == "PRIMARY KEY",
                    }
                )
    finally:
        if owns_conn and ctx is not None:
            ctx.__exit__(None, None, None)

    if owns_conn and use_cache:
        _CACHE["schema"] = result
        _CACHE["expires_at"] = now + TTL_SECONDS
    return result


def schema_to_prompt_text(schema: dict) -> str:
    lines = ["Database schema (PostgreSQL):", ""]
    for table, info in schema.get("tables", {}).items():
        lines.append(f"Table: {table}")
        for col in info.get("columns", []):
            pk_marker = " [PK]" if col.get("pk") else ""
            nullable = "" if col.get("nullable") else " NOT NULL"
            lines.append(f"  - {col['name']} ({col['type']}){pk_marker}{nullable}")
        lines.append("")
    return "\n".join(lines).strip()


def get_allowed_tables(schema: dict) -> set[str]:
    return {table.lower() for table in schema.get("tables", {})}
