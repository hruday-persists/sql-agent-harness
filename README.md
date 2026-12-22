# sql-agent-harness

A guardrailed Text-to-SQL engine built with Python, SQLite, `sqlglot`, Pydantic, and `pytest`.

## Architecture

```
Question
  │
  ▼
[get_schema_summary] ──► [SQLGenerator] ──► [validate_sql (sqlglot AST)] ──► [execute_readonly (?mode=ro)]
                               ▲                        │                              │
                               └────── bounded retry (max_attempts, error feedback) ───┘
```

- **[src/sql_agent/db.py](src/sql_agent/db.py):** Idempotent SQLite initialization (`init_db`), schema/FK introspection (`get_schema_summary`), and URI read-only execution (`?mode=ro` in `execute_readonly`).
- **[src/sql_agent/guardrail.py](src/sql_agent/guardrail.py):** Deterministic `sqlglot` AST validator (`validate_sql`) that rejects empty/comment-only input, syntax errors, multi-statement queries, and any write/DDL/admin AST nodes (`Insert`, `Update`, `Delete`, `Drop`, `Create`, `Alter`, `Pragma`, `Command`).
- **[src/sql_agent/agent.py](src/sql_agent/agent.py):** Bounded self-correction loop (`run_sql_agent`) using a pluggable `SQLGenerator` protocol and structured Pydantic `AgentResult` outputs.
- **[src/sql_agent/eval_runner.py](src/sql_agent/eval_runner.py):** Evaluation harness (`run_eval`) with curated `shop.db` test cases, including zero-order `LEFT JOIN` and blocked-write checks.

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
```

## Running Tests

```bash
pytest -v
```

## Running Evals

```bash
python -m sql_agent.eval_runner
```
