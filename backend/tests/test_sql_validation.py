from sql_validator import validate_sql


ALLOWED_TABLES = {"orders", "order_items"}


def assert_invalid(sql: str, expected_message: str):
    is_safe, message = validate_sql(sql, ALLOWED_TABLES)
    assert is_safe is False
    assert expected_message in message


def test_allows_simple_select():
    is_safe, message = validate_sql("SELECT order_id, amount FROM orders LIMIT 10;", ALLOWED_TABLES)
    assert is_safe is True
    assert message == ""


def test_blocks_drop_table():
    assert_invalid("DROP TABLE orders;", "Only SELECT queries are allowed")


def test_blocks_insert():
    assert_invalid("INSERT INTO orders (order_id) VALUES (1);", "Only SELECT queries are allowed")


def test_blocks_multiple_statements():
    assert_invalid("SELECT * FROM orders LIMIT 10; SELECT * FROM order_items LIMIT 10;", "Only one SQL statement")


def test_blocks_unknown_table():
    assert_invalid("SELECT * FROM users LIMIT 10;", "Tables not in allowed schema")


def test_blocks_pg_read_file():
    assert_invalid("SELECT pg_read_file('/etc/passwd') FROM orders LIMIT 10;", "Forbidden functions used")


def test_requires_limit():
    assert_invalid("SELECT * FROM orders;", "Query must include a LIMIT clause")


def test_allows_join_on_known_tables():
    sql = """
    SELECT o.order_id, oi.product
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    LIMIT 10;
    """
    is_safe, message = validate_sql(sql, ALLOWED_TABLES)
    assert is_safe is True
    assert message == ""


def test_allows_subquery_on_known_tables():
    sql = """
    SELECT order_id
    FROM orders
    WHERE order_id IN (
        SELECT order_id
        FROM order_items
        WHERE quantity > 1
        LIMIT 20
    )
    LIMIT 10;
    """
    is_safe, message = validate_sql(sql, ALLOWED_TABLES)
    assert is_safe is True
    assert message == ""


def test_blocks_data_modifying_cte():
    assert_invalid("WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x LIMIT 1", "read-only")


def test_requires_outer_limit():
    assert_invalid("SELECT * FROM orders WHERE EXISTS (SELECT 1 LIMIT 1)", "LIMIT clause")


def test_rejects_unbounded_limit():
    assert_invalid("SELECT * FROM orders LIMIT 100000", "between 1 and 200")


def test_rejects_row_locks():
    assert_invalid("SELECT * FROM orders LIMIT 10 FOR UPDATE", "locks")
