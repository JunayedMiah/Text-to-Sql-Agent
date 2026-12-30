"""Measure execution accuracy: does the agent's sQL return teh same result as my SQL"""

import argparse
import json
from datetime import date, datetime
from pathlib import Path

import duckdb

from sqlagent.database import UnsafeSQLError, run_sql

QUESTIONS = Path("eval/questions.json")


def clean(value: object) -> str:
    """Make equal values look equal like 5 and 5.0 or a date and the same day at midnight"""
    if isinstance(value, datetime):
        value = value.date() if value.time() == datetime.min.time() else value
    if isinstance(value, date):
        value = value.isoformat()
    if hasattr(value, "__float__"):
        return f"{float(value):.2f}"
    return str(value)


def same_result(rows_a: list[tuple], rows_b: list[tuple]) -> bool:
    """compare two results. The row order does not matter, the column order does."""
    a = sorted([clean(value) for value in row] for row in rows_a)
    b = sorted([clean(value) for value in row] for row in rows_b)
    return a == b


def check_reference_sql(questions: list[dict]) -> None:
    for item in questions:
        if item["sql"] is None:
            print(f"{item['id']} not answerable")
            continue
        try:
            result = run_sql(item["sql"])
        except (UnsafeSQLError, duckdb.Error) as error:
            print(f"{item['id']} ERROR {str(error).splitlines()[0]}")
            continue
        rows = sorted([clean(value) for value in row] for row in result.rows)
        print(f"{item['id']} rows={len(rows):<3} first={rows[0] if rows else None}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["dev", "test"])
    parser.add_argument("--check", action="store_true", help="only run my own SQL, no LLM")
    args = parser.parse_args()

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    questions = [item for item in questions if item["split"] == args.split]
    if args.check:
        check_reference_sql(questions)


if __name__ == "__main__":
    main()
