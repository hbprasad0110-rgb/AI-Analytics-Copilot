from __future__ import annotations

from psycopg2.extras import RealDictCursor

from db import connection


def list_metrics(org_id) -> list[dict]:
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, name, expression, description, created_at
                FROM semantic_metrics
                WHERE organization_id = %s
                ORDER BY name;
                """,
                (org_id,),
            )
            return cur.fetchall()


def create_metric(org_id, name: str, expression: str, description: str | None = None) -> dict:
    with connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                INSERT INTO semantic_metrics (organization_id, name, expression, description)
                VALUES (%s, %s, %s, %s)
                RETURNING id, name, expression, description, created_at;
                """,
                (org_id, name, expression, description),
            )
            row = cur.fetchone()
        conn.commit()
    return row


def delete_metric(org_id, metric_id: str) -> None:
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM semantic_metrics WHERE id = %s AND organization_id = %s;", (metric_id, org_id))
        conn.commit()


def metrics_to_prompt_text(org_id) -> str:
    metrics = list_metrics(org_id)
    if not metrics:
        return ""
    lines = ["Semantic metrics:"]
    for metric in metrics:
        description = f" - {metric['description']}" if metric.get("description") else ""
        lines.append(f"- {metric['name']}: {metric['expression']}{description}")
    return "\n".join(lines)
