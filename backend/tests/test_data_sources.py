import data_source_service


def test_encrypt_decrypt_without_key(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.delenv("CREDENTIAL_ENCRYPTION_KEY", raising=False)
    config = {"host": "localhost", "database": "copilot_db"}
    encrypted = data_source_service.encrypt_config(config)
    assert data_source_service.decrypt_config(encrypted) == config


def test_production_requires_encryption_key(monkeypatch):
    import pytest
    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("CREDENTIAL_ENCRYPTION_KEY", raising=False)
    with pytest.raises(RuntimeError, match="encryption"):
        data_source_service.encrypt_config({"password": "secret"})


def test_delete_source_detaches_organization_history_first(monkeypatch):
    calls = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql, params):
            calls.append((sql, params))

    class Conn:
        def cursor(self):
            return Cursor()

        def commit(self):
            calls.append(("COMMIT", ()))

    class Context:
        def __enter__(self):
            return Conn()

        def __exit__(self, *args):
            pass

    monkeypatch.setattr(data_source_service, "connection", lambda: Context())
    data_source_service.delete_data_source("source-1", "org-1")
    assert "UPDATE query_history" in calls[0][0]
    assert calls[0][1] == ("source-1", "org-1")
    assert "DELETE FROM data_sources" in calls[1][0]
    assert calls[2][0] == "COMMIT"


def test_refresh_schema_uses_selected_source(monkeypatch):
    closed = {"value": False}

    class FakeConn:
        def close(self):
            closed["value"] = True

    monkeypatch.setattr(
        data_source_service,
        "get_data_source",
        lambda ds_id, org_id: {"id": ds_id, "type": "postgres", "connection_config": {"database": "db"}},
    )
    monkeypatch.setattr(data_source_service, "_connect_postgres", lambda config: FakeConn())
    monkeypatch.setattr(data_source_service, "discover_schema", lambda conn=None, use_cache=False: {"tables": {"orders": {"columns": []}}})

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def execute(self, *args, **kwargs):
            return None

    class AppConn:
        def cursor(self):
            return Cursor()

        def commit(self):
            return None

    class Ctx:
        def __enter__(self):
            return AppConn()

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(data_source_service, "connection", lambda: Ctx())
    assert data_source_service.refresh_schema("ds1", "org1")["tables"]
    assert closed["value"] is True


def test_run_data_source_sql_returns_rows(monkeypatch):
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def execute(self, sql, params=None):
            self.sql = sql

        def fetchall(self):
            return [{"ok": 1}]

    class Conn:
        def set_session(self, **kwargs):
            assert kwargs == {"readonly": True, "autocommit": False}

        def cursor(self, cursor_factory=None):
            return Cursor()

        def close(self):
            return None

    monkeypatch.setattr(
        data_source_service,
        "get_data_source",
        lambda ds_id, org_id: {"id": ds_id, "type": "postgres", "connection_config": {"database": "db"}},
    )
    monkeypatch.setattr(data_source_service, "_connect_postgres", lambda config: Conn())
    assert data_source_service.run_data_source_sql("ds1", "org1", "SELECT 1 LIMIT 1") == [{"ok": 1}]


def test_list_data_sources_uses_portable_jsonb_key_count(monkeypatch):
    captured = {}

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def execute(self, sql, params):
            captured["sql"] = sql
            captured["params"] = params

        def fetchall(self):
            return []

    class Conn:
        def cursor(self, cursor_factory=None):
            return Cursor()

    class Ctx:
        def __enter__(self):
            return Conn()

        def __exit__(self, *args):
            return None

    monkeypatch.setattr(data_source_service, "connection", lambda: Ctx())
    assert data_source_service.list_data_sources("org1") == []
    assert "jsonb_object_keys" in captured["sql"]
    assert "jsonb_object_length" not in captured["sql"]
