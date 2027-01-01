import httpx
import pytest
from conftest import FakeLLM
from fastapi.testclient import TestClient
from openai import APIConnectionError

from sqlagent.agent import SQLAgent
from sqlagent.api import app, get_agent


@pytest.fixture
def ask():
    """Send one question to the API while a fake LLM gives the prepared replies."""

    def send(*replies, question="Revenue per country?"):
        app.dependency_overrides[get_agent] = lambda: SQLAgent(FakeLLM(*replies), max_attempts=2)
        return TestClient(app).post("/ask", json={"question": question})

    yield send
    app.dependency_overrides.clear()


def test_ok(ask):
    body = ask({"sql": "select country, total_revenue from country_sales order by 1"}).json()
    assert body["status"] == "ok"
    assert body["rows"] == [["France", 30.0], ["Germany", 35.0]]
    assert body["chart"]["type"] == "bar"


def test_not_answerable(ask):
    assert ask({"sql": None, "reason": "No cost data."}).json()["status"] == "not_answerable"


def test_failed(ask):
    assert ask("no json", "no json").json()["status"] == "failed"


def test_llm_offline(ask):
    error = APIConnectionError(request=httpx.Request("POST", "http://localhost"))
    assert ask(error).status_code == 503


def test_empty_question_is_rejected(ask):
    assert ask(question="").status_code == 422
