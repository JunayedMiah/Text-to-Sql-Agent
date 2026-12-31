import json
from datetime import date, datetime
from decimal import Decimal

import pytest
from conftest import FakeLLM
from evaluate import clean, is_correct, run_evaluation, same_result

from sqlagent.agent import SQLAgent


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Germany", "Germany"),
        (5, "5.00"),
        (5.0, "5.00"),
        (Decimal("5"), "5.00"),
        (22.404, "22.40"),
        (date(2011, 1, 1), "2011-01-01"),
        (datetime(2011, 1, 1), "2011-01-01"),
    ],
)
def test_clean(value, expected):
    assert clean(value) == expected


def test_same_result():
    assert same_result([(1, "a"), (2, "b")], [(2.0, "b"), (1.0, "a")])
    assert not same_result([(1,)], [(1,), (1,)])
    assert not same_result([("a", 1)], [(1, "a")])


def test_correct_and_wrong_sql():
    right = SQLAgent(FakeLLM({"sql": "select 4"})).ask("How many rows?")
    wrong = SQLAgent(FakeLLM({"sql": "select 5"})).ask("How many rows?")
    assert is_correct("select count(*) from orders", right)
    assert not is_correct("select count(*) from orders", wrong)


def test_agents_gives_no_result():
    refused = SQLAgent(FakeLLM({"sql": None})).ask("How many rows?")
    assert not is_correct("select count(*) from orders", refused)


def test_question_without_answer():
    refused = SQLAgent(FakeLLM({"sql": None})).ask("Profit?")
    invented = SQLAgent(FakeLLM({"sql": "select 42"})).ask("Profit?")
    broken = SQLAgent(FakeLLM("no json"), max_attempts=1).ask("Profit?")
    assert is_correct(None, refused)
    assert not is_correct(None, invented)
    assert not is_correct(None, broken)


def test_run_evaluation_counts_and_saves(tmp_path, monkeypatch):
    monkeypatch.setattr("evaluate.RESULTS", tmp_path)
    questions = [
        {"id": "a", "question": "Rows?", "sql": "select count(*) from orders"},
        {"id": "b", "question": "Revenue?", "sql": "select sum(total_amount) from orders"},
        {"id": "c", "question": "Profit?", "sql": None},
    ]
    agent = SQLAgent(FakeLLM({"sql": "select 4"}, {"sql": "select 1"}, {"sql": None}))

    accuracy = run_evaluation(questions, agent, "demo")

    records = json.loads((tmp_path / "demo.json").read_text(encoding="utf-8"))["records"]
    assert accuracy == pytest.approx(2 / 3)
    assert [record["correct"] for record in records] == [True, False, True]
    assert records[1]["sql"] == "select 1"
