"""Bounded self-correction SQL agent loop."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, Field

from sql_agent.db import execute_readonly, get_schema_summary
from sql_agent.guardrail import UnsafeSQLError, validate_sql


class SQLGenerator(Protocol):
    """Callable interface for generating SQL from a question, schema, and optional error feedback."""

    def __call__(
        self,
        question: str,
        schema: str,
        error_feedback: str | None = None,
    ) -> str: ...


class AttemptRecord(BaseModel):
    """Single generation/validation/execution attempt."""

    attempt: int
    sql: str
    error: str | None = None


class AgentResult(BaseModel):
    """Final outcome of a bounded SQL agent run."""

    success: bool
    question: str
    sql: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[tuple[Any, ...]] = Field(default_factory=list)
    attempts: int
    history: list[AttemptRecord] = Field(default_factory=list)
    error: str | None = None


def run_sql_agent(
    question: str,
    db_path: Path,
    generator: SQLGenerator,
    max_attempts: int = 3,
) -> AgentResult:
    """Run a bounded generate -> validate -> execute self-correction loop.

    Args:
        question: Natural-language question to answer.
        db_path: Path to the SQLite database file.
        generator: Callable producing candidate SQL given question, schema, and error feedback.
        max_attempts: Maximum number of generation attempts (>= 1).

    Returns:
        AgentResult containing execution results on success or failure history.

    Raises:
        ValueError: If question is empty or max_attempts < 1.
    """
    if not question.strip():
        raise ValueError("question must be a non-empty string.")
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")

    schema = get_schema_summary(db_path)
    history: list[AttemptRecord] = []
    error_feedback: str | None = None

    for attempt in range(1, max_attempts + 1):
        candidate_sql = generator(question, schema, error_feedback)

        try:
            validated_sql = validate_sql(candidate_sql)
            columns, rows = execute_readonly(db_path, validated_sql)
        except (UnsafeSQLError, sqlite3.Error) as exc:
            error_feedback = f"{type(exc).__name__}: {exc}"
            history.append(
                AttemptRecord(attempt=attempt, sql=candidate_sql, error=error_feedback)
            )
            continue

        history.append(AttemptRecord(attempt=attempt, sql=validated_sql, error=None))
        return AgentResult(
            success=True,
            question=question,
            sql=validated_sql,
            columns=columns,
            rows=rows,
            attempts=attempt,
            history=history,
            error=None,
        )

    return AgentResult(
        success=False,
        question=question,
        sql=None,
        columns=[],
        rows=[],
        attempts=max_attempts,
        history=history,
        error=error_feedback,
    )
