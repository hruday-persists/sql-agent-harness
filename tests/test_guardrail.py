"""Tests for the sqlglot AST guardrail."""

import pytest

from sql_agent.guardrail import UnsafeSQLError, validate_sql


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "SELECT id, name FROM customers WHERE country = 'US';",
        (
            "SELECT c.name, SUM(o.total) AS revenue "
            "FROM customers c "
            "JOIN orders o ON c.id = o.customer_id "
            "GROUP BY c.id, c.name "
            "ORDER BY revenue DESC LIMIT 10"
        ),
        (
            "WITH recent_orders AS ("
            "  SELECT customer_id, total FROM orders WHERE created_at >= '2026-01-01'"
            ") "
            "SELECT customer_id, COUNT(*) FROM recent_orders GROUP BY customer_id"
        ),
        "SELECT name FROM customers UNION SELECT name FROM suppliers",
        "SELECT id FROM orders EXCEPT SELECT order_id FROM refunds",
        "SELECT id FROM customers INTERSECT SELECT customer_id FROM orders",
    ],
)
def test_validate_sql_allows_valid_read_queries(sql: str) -> None:
    normalized = validate_sql(sql)
    assert isinstance(normalized, str)
    assert len(normalized) > 0


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   \n\t  ",
        "-- only a comment",
        ";;;",
    ],
)
def test_validate_sql_rejects_empty_or_comment_only_input(sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM",
        "SELECT (1 + 2",
        "NOT VALID SQL AT ALL ???",
    ],
)
def test_validate_sql_rejects_syntax_errors(sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1; SELECT 2;",
        "SELECT * FROM customers; DROP TABLE customers;",
        "SELECT * FROM customers; DELETE FROM orders;",
    ],
)
def test_validate_sql_rejects_multi_statement_queries(sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO customers (name) VALUES ('evil')",
        "UPDATE customers SET name = 'evil' WHERE id = 1",
        "DELETE FROM orders WHERE id = 1",
        "DROP TABLE customers",
        "CREATE TABLE hacked (id INTEGER)",
        "ALTER TABLE customers ADD COLUMN hacked TEXT",
        "PRAGMA table_info(customers)",
        "PRAGMA journal_mode = WAL",
        "VACUUM",
        "ATTACH DATABASE 'evil.db' AS evil",
        "WITH deleted AS (DELETE FROM orders RETURNING *) SELECT * FROM deleted",
    ],
)
def test_validate_sql_rejects_non_read_operations(sql: str) -> None:
    with pytest.raises(UnsafeSQLError):
        validate_sql(sql)


def test_unsafe_sql_error_is_value_error_subclass() -> None:
    assert issubclass(UnsafeSQLError, ValueError)
