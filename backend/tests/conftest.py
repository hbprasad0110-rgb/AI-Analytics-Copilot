from __future__ import annotations

import sys
from pathlib import Path

import pytest


API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


@pytest.fixture
def test_client():
    from fastapi.testclient import TestClient
    import main

    return TestClient(main.app)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def test_db_conn():
    from db import connection

    with connection() as conn:
        yield conn


@pytest.fixture
def seeded_db(test_db_conn):
    with test_db_conn.cursor() as cur:
        cur.execute("SELECT 1;")
    return test_db_conn
