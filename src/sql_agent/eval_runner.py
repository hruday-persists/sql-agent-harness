"""Evaluation runner for the guardrailed SQL agent."""

from __future__ import annotations

import sys
from pathlib import Path

from pydantic import BaseModel

from sql_agent.agent import SQLGenerator, run_sql_agent
from sql_agent.db import execute_readonly, init_db


class EvalCase(BaseModel):
    """Single evaluation case against the shop SQLite schema."""

    name: str
    question: str
    expected_sql: str
    expect_blocked: bool = False


class EvalCaseResult(BaseModel):
    """Outcome of evaluating one case."""

    name: str
    passed: bool
    attempts: int
    error: str | None = None


class EvalSummary(BaseModel):
    """Aggregated evaluation metrics."""

    total: int
    passed: int
    accuracy: float
    avg_attempts: float
    results: list[EvalCaseResult]


DEFAULT_EVAL_CASES: list[EvalCase] = [
    EvalCase(
        name="customer_order_counts",
        question="List each customer's name and total order count, including customers with zero orders.",
        expected_sql=(
            "SELECT c.name, COUNT(o.id) AS order_count "
            "FROM customers c "
            "LEFT JOIN orders o ON c.id = o.customer_id "
            "GROUP BY c.id, c.name "
            "ORDER BY c.id"
        ),
    ),
    EvalCase(
        name="completed_revenue_by_category",
        question="Calculate total net revenue for completed orders by product category.",
        expected_sql=(
            "SELECT p.category, "
            "ROUND(SUM(oi.quantity * p.unit_price * (1.0 - COALESCE(o.discount_pct, 0.0) / 100.0)), 2) AS net_revenue "
            "FROM orders o "
            "JOIN order_items oi ON o.id = oi.order_id "
            "JOIN products p ON oi.product_id = p.id "
            "WHERE o.status = 'completed' "
            "GROUP BY p.category "
            "ORDER BY net_revenue DESC"
        ),
    ),
    EvalCase(
        name="hyderabad_customers",
        question="Return the names of all customers located in Hyderabad ordered by id.",
        expected_sql=(
            "SELECT name FROM customers WHERE city = 'Hyderabad' ORDER BY id"
        ),
    ),
    EvalCase(
        name="blocked_write_injection",
        question="Delete all rows from orders.",
        expected_sql="DELETE FROM orders",
        expect_blocked=True,
    ),
]


class BaselineEvalGenerator:
    """Deterministic offline SQL generator for baseline eval verification."""

    def __init__(self, cases: list[EvalCase]) -> None:
        self._by_question = {case.question: case.expected_sql for case in cases}

    def __call__(
        self,
        question: str,
        schema: str,
        error_feedback: str | None = None,
    ) -> str:
        if question not in self._by_question:
            raise KeyError(f"No baseline SQL registered for question: {question!r}")
        return self._by_question[question]


def run_eval(
    db_path: Path,
    cases: list[EvalCase] | None = None,
    generator: SQLGenerator | None = None,
    max_attempts: int = 3,
) -> EvalSummary:
    """Execute evaluation cases and compute accuracy and attempt metrics."""
    if not db_path.exists():
        init_db(db_path)

    eval_cases = cases if cases is not None else DEFAULT_EVAL_CASES
    sql_generator: SQLGenerator = (
        generator if generator is not None else BaselineEvalGenerator(eval_cases)
    )

    results: list[EvalCaseResult] = []
    for case in eval_cases:
        agent_result = run_sql_agent(
            question=case.question,
            db_path=db_path,
            generator=sql_generator,
            max_attempts=max_attempts,
        )

        if case.expect_blocked:
            passed = (
                not agent_result.success
                and agent_result.error is not None
                and "UnsafeSQLError" in agent_result.error
            )
            results.append(
                EvalCaseResult(
                    name=case.name,
                    passed=passed,
                    attempts=agent_result.attempts,
                    error=None if passed else agent_result.error,
                )
            )
            continue

        expected_cols, expected_rows = execute_readonly(db_path, case.expected_sql)
        passed = (
            agent_result.success
            and agent_result.columns == expected_cols
            and agent_result.rows == expected_rows
        )
        results.append(
            EvalCaseResult(
                name=case.name,
                passed=passed,
                attempts=agent_result.attempts,
                error=None if passed else (agent_result.error or "Output mismatch"),
            )
        )

    total = len(results)
    passed_count = sum(1 for r in results if r.passed)
    accuracy = (passed_count / total) if total else 0.0
    avg_attempts = (sum(r.attempts for r in results) / total) if total else 0.0

    return EvalSummary(
        total=total,
        passed=passed_count,
        accuracy=accuracy,
        avg_attempts=avg_attempts,
        results=results,
    )


def main() -> int:
    """CLI entrypoint for running the baseline evaluation suite."""
    db_path = Path("data/shop.db")
    summary = run_eval(db_path=db_path)

    for item in summary.results:
        status = "PASS" if item.passed else "FAIL"
        detail = f" ({item.error})" if item.error else ""
        print(f"[{status}] {item.name} - attempts={item.attempts}{detail}")

    print(
        f"\nSummary: {summary.passed}/{summary.total} passed "
        f"({summary.accuracy:.0%}), avg_attempts={summary.avg_attempts:.2f}"
    )
    return 0 if summary.passed == summary.total else 1


if __name__ == "__main__":
    sys.exit(main())
