"""Build and search a small, deterministic index of database schema metadata."""

from __future__ import annotations

import re


def _tokens(text: str) -> set[str]:
    expanded = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return set(re.findall(r"[a-z0-9]+", expanded.lower()))


def build_schema_index(schema: dict) -> dict:
    """Index identifiers only; connection secrets and customer rows are never indexed."""
    terms: dict[str, list[str]] = {}
    for table, details in schema.get("tables", {}).items():
        words = _tokens(table)
        for column in details.get("columns", []):
            words.update(_tokens(str(column.get("name", ""))))
        for word in words:
            terms.setdefault(word, []).append(table)
    return {"version": 1, "terms": {word: sorted(tables) for word, tables in sorted(terms.items())}}


def rank_schema_tables(question: str, schema: dict, index: dict) -> list[str]:
    tables = schema.get("tables", {})
    scores = {table: 0 for table in tables}
    for word in _tokens(question):
        for table in index.get("terms", {}).get(word, []):
            if table in scores:
                scores[table] += 1
    return sorted(tables, key=lambda table: (-scores[table], table.lower()))


def ordered_schema(schema: dict, table_order: list[str]) -> dict:
    tables = schema.get("tables", {})
    return {**schema, "tables": {name: tables[name] for name in table_order if name in tables}}
