"""Tests for the bounded SQL agent and evaluation runner."""

from pathlib import Path

import pytest

from sql_agent.agent import run_sql_agent
from sql_agent.db import init_db
from sql_agent.eval_runner import run_eval


def test_run_sql_agent_succeeds_first_attempt(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    def generator(question: str, schema: str, error_feedback: str | None = None) -> str:
        assert "TABLE customers" in schema
        assert error_feedback is None
        return "SELECT name FROM customers WHERE city = 'Hyderabad' ORDER BY id"

    result = run_sql_agent("Hyderabad customers", db_path, generator)

    assert result.success is True
    assert result.attempts == 1
    assert result.columns == ["name"]
    assert result.rows == [("Aarav Sharma",), ("Rohan Verma",)]
    assert result.error is None
    assert len(result.history) == 1


def test_run_sql_agent_recovers_from_unsafe_sql_error(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    seen_feedback: list[str | None] = []

    def generator(question: str, schema: str, error_feedback: str | None = None) -> str:
        seen_feedback.append(error_feedback)
        if len(seen_feedback) == 1:
            return "DROP TABLE customers"
        return "SELECT COUNT(*) AS total_customers FROM customers"

    result = run_sql_agent("Count customers", db_path, generator, max_attempts=3)

    assert result.success is True
    assert result.attempts == 2
    assert result.rows == [(6,)]
    assert seen_feedback[0] is None
    assert seen_feedback[1] is not None and "UnsafeSQLError" in seen_feedback[1]
    assert len(result.history) == 2
    assert result.history[0].error is not None
    assert result.history[1].error is None


def test_run_sql_agent_recovers_from_sqlite_error(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    calls = 0

    def generator(question: str, schema: str, error_feedback: str | None = None) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "SELECT nonexistent_column FROM customers"
        return "SELECT COUNT(*) AS total_orders FROM orders"

    result = run_sql_agent("Count orders", db_path, generator, max_attempts=3)

    assert result.success is True
    assert result.attempts == 2
    assert result.rows == [(10,)]
    assert result.history[0].error is not None
    assert "OperationalError" in result.history[0].error


def test_run_sql_agent_exhausts_max_attempts(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    def always_bad(question: str, schema: str, error_feedback: str | None = None) -> str:
        return "DELETE FROM orders"

    result = run_sql_agent("Delete orders", db_path, always_bad, max_attempts=2)

    assert result.success is False
    assert result.attempts == 2
    assert result.sql is None
    assert result.rows == []
    assert result.error is not None and "UnsafeSQLError" in result.error
    assert len(result.history) == 2


def test_run_sql_agent_validates_inputs(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    def dummy(question: str, schema: str, error_feedback: str | None = None) -> str:
        return "SELECT 1"

    with pytest.raises(ValueError, match="max_attempts"):
        run_sql_agent("Valid question", db_path, dummy, max_attempts=0)

    with pytest.raises(ValueError, match="question"):
        run_sql_agent("   ", db_path, dummy, max_attempts=1)


def test_eval_runner_baseline_passes_all_cases(tmp_path: Path) -> None:
    db_path = tmp_path / "eval.db"
    summary = run_eval(db_path=db_path)

    assert summary.total == 4
    assert summary.passed == 4
    assert summary.accuracy == 1.0
