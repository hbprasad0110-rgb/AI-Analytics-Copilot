import schema_discovery
from schema_discovery import get_allowed_tables, schema_to_prompt_text


def test_get_allowed_tables():
    assert get_allowed_tables({"tables": {"orders": {}, "order_items": {}}}) == {"orders", "order_items"}


def test_schema_to_prompt_text_includes_columns():
    text = schema_to_prompt_text({"tables": {"orders": {"columns": [{"name": "id", "type": "integer", "pk": True, "nullable": False}]}}})
    assert "Table: orders" in text
    assert "id (integer)" in text


def test_schema_to_prompt_text_handles_empty_schema():
    assert "Database schema" in schema_to_prompt_text({"tables": {}})


def test_external_schema_does_not_replace_default_cache(monkeypatch):
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql):
            pass

        def fetchall(self):
            return [("external", "id", "integer", "NO", "PRIMARY KEY")]

    class Conn:
        def cursor(self):
            return Cursor()

    default = {"tables": {"orders": {"columns": []}}}
    monkeypatch.setattr(schema_discovery, "_CACHE", {"schema": default, "expires_at": float("inf")})
    result = schema_discovery.discover_schema(conn=Conn(), use_cache=False)
    assert "external" in result["tables"]
    assert schema_discovery.discover_schema() == default
