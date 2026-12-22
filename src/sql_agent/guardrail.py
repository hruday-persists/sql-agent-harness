"""Deterministic AST-based SQL guardrail using sqlglot."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

FORBIDDEN_EXPRESSIONS: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Pragma,
    exp.Command,
)

ALLOWED_ROOT_EXPRESSIONS: tuple[type[exp.Expression], ...] = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
    exp.Subquery,
)


class UnsafeSQLError(ValueError):
    """Raised when SQL fails validation or attempts non-read-only operations."""


def validate_sql(sql: str) -> str:
    """Validate that SQL is a single, syntactically valid read-only SQLite query.

    Args:
        sql: Raw SQL string to validate.

    Returns:
        Normalized SQLite query string.

    Raises:
        UnsafeSQLError: If the SQL is empty, unparseable, contains multiple
            statements, or includes any non-read-only AST nodes.
    """
    if not isinstance(sql, str) or not sql.strip():
        raise UnsafeSQLError("SQL query must be a non-empty string.")

    try:
        parsed = sqlglot.parse(sql, read="sqlite")
    except ParseError as exc:
        raise UnsafeSQLError(f"Invalid SQL syntax: {exc}") from exc

    statements = [stmt for stmt in parsed if stmt is not None]
    if not statements:
        raise UnsafeSQLError("SQL query contains no executable statements.")
    if len(statements) > 1:
        raise UnsafeSQLError("Multiple SQL statements are not allowed.")

    root = statements[0]

    # Walk the entire AST so write operations hidden inside CTEs or subqueries are caught.
    for node in root.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            raise UnsafeSQLError(
                f"Forbidden SQL operation detected: {type(node).__name__}"
            )

    if not isinstance(root, ALLOWED_ROOT_EXPRESSIONS):
        raise UnsafeSQLError(
            f"Only read-only SELECT queries are allowed, got: {type(root).__name__}"
        )

    return root.sql(dialect="sqlite")
