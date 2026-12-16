from __future__ import annotations

import io
import sqlite3
import threading
import time
import uuid

import pandas as pd

MAX_BYTES = 50 * 1024 * 1024
SESSION_TTL_SECONDS = 2 * 60 * 60
_SESSIONS: dict[str, dict] = {}


def _duckdb():
    import duckdb

    return duckdb


class SqliteUploadConnection:
    def __init__(self, df: pd.DataFrame):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.lock = threading.Lock()
        df.to_sql("uploaded_data", self.conn, index=False, if_exists="replace")

    def execute(self, sql: str):
        with self.lock:
            return SqliteUploadResult(pd.read_sql_query(sql, self.conn))

    def close(self):
        with self.lock:
            self.conn.close()


class SqliteUploadResult:
    def __init__(self, df: pd.DataFrame):
        self.df = df

    def fetchdf(self):
        return self.df


def create_upload_session(file_bytes: bytes, filename: str, org_id, user_id) -> dict:
    if len(file_bytes) > MAX_BYTES:
        raise ValueError("File exceeds 50 MB limit")

    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(file_bytes))
    elif lower.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(file_bytes))
    else:
        raise ValueError("Only CSV and Excel uploads are supported")

    session_id = str(uuid.uuid4())
    try:
        conn = _duckdb().connect(database=":memory:")
        conn.register("uploaded_data", df)
    except ModuleNotFoundError:
        conn = SqliteUploadConnection(df)
    schema_text = _schema_text_from_dataframe(df)
    _SESSIONS[session_id] = {
        "conn": conn,
        "created_at": time.time(),
        "org_id": str(org_id),
        "user_id": str(user_id),
        "schema_text": schema_text,
    }
    return {
        "session_id": session_id,
        "schema_text": schema_text,
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
    }


def query_upload_session(session_id: str, sql: str) -> list[dict]:
    expire_old_sessions()
    session = _SESSIONS.get(session_id)
    if not session:
        raise KeyError("Upload session not found or expired")
    rows = session["conn"].execute(sql).fetchdf()
    return rows.to_dict(orient="records")


def get_upload_session(session_id: str) -> dict | None:
    expire_old_sessions()
    return _SESSIONS.get(session_id)


def expire_old_sessions():
    now = time.time()
    expired = [sid for sid, value in _SESSIONS.items() if now - value["created_at"] > SESSION_TTL_SECONDS]
    for sid in expired:
        try:
            _SESSIONS[sid]["conn"].close()
        finally:
            _SESSIONS.pop(sid, None)


def _schema_text_from_dataframe(df: pd.DataFrame) -> str:
    lines = ["Database schema (DuckDB):", "", "Table: uploaded_data"]
    for col, dtype in df.dtypes.items():
        lines.append(f"  - {col} ({dtype})")
    return "\n".join(lines)
