import sqlite3
from pathlib import Path
import pytest

from sql_agent.db import execute_readonly, get_schema_summary, init_db


def test_init_db_is_idempotent(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    init_db(db_file)
    init_db(db_file)  # calling twice must not crash or double rows

    _, rows = execute_readonly(db_file, "SELECT COUNT(*) FROM customers;")
    assert rows[0][0] == 6


def test_get_schema_summary_lists_tables_and_fks(tmp_path: Path):
    db_file = tmp_path / "test.db"
    init_db(db_file)
    schema = get_schema_summary(db_file)
    assert "TABLE customers" in schema
    assert "TABLE orders" in schema
    assert "unit_price" in schema
    assert "FK:" in schema

def test_execute_readonly_join_returns_columns_and_rows(tmp_path:Path)->None:
    db_file = tmp_path / "test.db"
    init_db(db_file)
    sql = """
        SELECT c.name , COUNT(o.id) AS order_count
        FROM customers c
        LEFT JOIN orders o ON c.id = o.customer_id
        GROUP BY c.id;
        """
    columns,rows = execute_readonly(db_file, sql)

    assert columns == ["name","order_count"]
    counts_by_name = dict(rows)
    assert counts_by_name["Sneha Reddy"] == 0
    assert counts_by_name["Aarav Sharma"] == 2


# YOUR TURN 2: Write test_execute_readonly_join_returns_columns_and_rows(tmp_path: Path)
# - call init_db(db_file)
# - run a LEFT JOIN query counting orders per customer
# - assert column names match and Sneha Reddy has 0 orders


def test_execute_readonly_blocks_writes(tmp_path: Path) -> None:
    db_file = tmp_path / "test.db"
    init_db(db_file)

    with pytest.raises(sqlite3.OperationalError):
        execute_readonly(db_file, "DELETE FROM customers;")