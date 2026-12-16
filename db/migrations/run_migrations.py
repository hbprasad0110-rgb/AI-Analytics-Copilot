from __future__ import annotations

from pathlib import Path
import sys

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))
from db import connection  # noqa: E402

load_dotenv()


def run_migrations():
    migrations_dir = Path(__file__).resolve().parent
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                  filename TEXT PRIMARY KEY,
                  applied_at TIMESTAMP DEFAULT NOW()
                );
                """
            )
            for path in sorted(migrations_dir.glob("*.sql")):
                cur.execute("SELECT 1 FROM schema_migrations WHERE filename = %s;", (path.name,))
                if cur.fetchone():
                    continue
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute("INSERT INTO schema_migrations (filename) VALUES (%s);", (path.name,))
        conn.commit()


if __name__ == "__main__":
    run_migrations()
