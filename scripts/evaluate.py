"""Measure execution accuracy: does the agent's sQL return teh same result as my SQL"""

import argparse
import json
from datetime import date, datetime
from pathlib import Path

import duckdb

from sqlagent import config
from sqlagent.agent import Answer, SQLAgent
from sqlagent.database import UnsafeSQLError, run_sql

QUESTIONS = Path("eval/questions.json")
RESULTS = Path("eval/results")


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


def is_correct(expected_sql: str | None, answer: Answer) -> bool:
    if expected_sql is None:
        return answer.sql is None and len(answer.errors) < answer.attempts
    return answer.result is not None and same_result(run_sql(expected_sql).rows, answer.result.rows)


def save(name: str, records: list[dict]) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    data = {"model": config.LLM_MODEL, "records": records}
    text = json.dumps(data, indent=2, ensure_ascii=False)
    (RESULTS / f"{name}.json").write_text(text, encoding="utf-8")


def run_evaluation(questions: list[dict], agent: SQLAgent, name: str) -> float:
    records = []
    for item in questions:
        answer = agent.ask(item["question"])
        correct = is_correct(item["sql"], answer)
        records.append(
            {
                "id": item["id"],
                "question": item["question"],
                "correct": correct,
                "reason": answer.reason,
                "sql": answer.sql,
                "expected_sql": item["sql"],
                "attempts": answer.attempts,
                "errors": answer.errors,
                "seconds": answer.seconds,
            }
        )
        save(name, records)
        print(f"{item['id']}   {'OK  ' if correct else 'WRONG'}  {answer.seconds:>6} s")
    total = len(records)
    good = sum(record["correct"] for record in records)
    seconds = sum(record["seconds"] for record in records) / total
    accuracy = good / total
    print(f"\nExecution accuracy: {good}/{total} = {good / total:.1%}")
    print(f"Average time:     {seconds:.1f} s")
    return accuracy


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
    parser.add_argument("--no-comments", action="store_true", help="hide the schema comments")
    parser.add_argument("--max-attempts", type=int, default=config.MAX_ATTEMPTS)
    args = parser.parse_args()

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    questions = [item for item in questions if item["split"] == args.split]
    if args.check:
        check_reference_sql(questions)
        return

    agent = SQLAgent(max_attempts=args.max_attempts, with_comments=not args.no_comments)
    comments = "without" if args.no_comments else "with"
    name = f"{args.split}_{comments}_comments_{args.max_attempts}_attempts"
    run_evaluation(questions, agent, name)


if __name__ == "__main__":
    main()
