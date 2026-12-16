from __future__ import annotations

import sqlglot
from sqlglot import errors, exp


FORBIDDEN_FUNCTIONS = {"pg_read_file", "pg_ls_dir", "copy", "lo_import", "lo_export"}


def validate_sql(sql: str, allowed_tables: set[str]) -> tuple[bool, str]:
    """
    Validate that generated SQL is a safe, single PostgreSQL SELECT statement.
    """
    if not sql or not sql.strip():
        return False, "SQL is empty."

    try:
        statements = sqlglot.parse(sql, dialect="postgres")
    except errors.ParseError as exc:
        return False, f"SQL parse error: {exc}"

    statements = [stmt for stmt in statements if stmt is not None]
    if len(statements) != 1:
        return False, "Only one SQL statement is allowed."

    stmt = statements[0]
    if not isinstance(stmt, exp.Select):
        return False, f"Only SELECT queries are allowed. Got: {type(stmt).__name__}."

    if any(isinstance(node, (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Merge)) for node in stmt.walk()):
        return False, "Only read-only SELECT queries are allowed."
    if stmt.args.get("locks") or stmt.args.get("into"):
        return False, "SELECT locks and SELECT INTO are not allowed."

    normalized_allowed_tables = {table.lower() for table in allowed_tables}
    tables_used = _tables_used(stmt)
    forbidden_tables = tables_used - normalized_allowed_tables
    if forbidden_tables:
        table_list = ", ".join(sorted(forbidden_tables))
        return False, f"Tables not in allowed schema: {table_list}."

    functions_used = {
        function_name
        for node in stmt.walk()
        if (function_name := _function_name(node))
    }
    bad_functions = functions_used & FORBIDDEN_FUNCTIONS
    if bad_functions:
        function_list = ", ".join(sorted(bad_functions))
        return False, f"Forbidden functions used: {function_list}."

    limit = stmt.args.get("limit")
    if not isinstance(limit, exp.Limit):
        return False, "Query must include a LIMIT clause."
    value = limit.expression
    if not isinstance(value, exp.Literal) or not value.is_int or not 1 <= int(value.this) <= 200:
        return False, "LIMIT must be an integer between 1 and 200."

    return True, ""


def _tables_used(stmt: exp.Expression) -> set[str]:
    cte_names = {cte.alias_or_name.lower() for cte in stmt.find_all(exp.CTE) if cte.alias_or_name}
    return {
        table.name.lower()
        for table in stmt.find_all(exp.Table)
        if table.name and table.name.lower() not in cte_names
    }


def _function_name(node: exp.Expression) -> str:
    if isinstance(node, exp.Anonymous):
        return node.name.lower()
    if isinstance(node, exp.Func) and node.sql_name():
        return node.sql_name().lower()
    return ""
