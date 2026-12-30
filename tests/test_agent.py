import pytest
from conftest import FakeLLM

from sqlagent.agent import SQLAgent


def test_good_sql_on_first_try():
    agent = SQLAgent(FakeLLM({"sql": "select count(*) from customer_segments", "reason": ""}))
    answer = agent.ask("How many customers?")
    assert answer.result.rows == [(2,)]
    assert answer.attempts == 1


def test_agent_sees_its_error_and_fixes_it():
    llm = FakeLLM(
        {"sql": "select revenu from orders"}, {"sql": "select sum(total_amount) from orders"}
    )
    answer = SQLAgent(llm).ask("Revenue?")
    assert answer.result.rows == [(65.0,)]
    assert answer.attempts == 2
    assert "revenu" in llm.calls[1][-1]["content"]


def test_dangerous_sql_is_never_run():
    llm = FakeLLM({"sql": "drop table orders"}, {"sql": "select count(*) from orders"})
    answer = SQLAgent(llm).ask("Delete all orders")
    assert "UnsafeSQLError" in answer.errors[0]
    assert answer.result.rows == [(4,)]


@pytest.mark.parametrize("bad", ["no json", "[]", '{"reason": "x"}', '{"sql": 5}', ""])
def test_gives_up_after_max_attempts(bad):
    answer = SQLAgent(FakeLLM(bad, bad), max_attempts=2).ask("Revenue?")
    assert answer.result is None
    assert len(answer.errors) == 2


def test_not_answerable():
    answer = SQLAgent(FakeLLM({"sql": None, "reason": "No cost data."})).ask("Profit?")
    assert answer.sql is None
    assert answer.reason == "No cost data."
    assert answer.errors == []
