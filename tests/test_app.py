from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).parents[1] / "app.py"
ANSWER = {
    "status": "ok",
    "sql": "select 1",
    "reason": "",
    "columns": ["country", "revenue"],
    "rows": [["Germany", 35.0], ["France", 30.0]],
    "truncated": False,
    "chart": {
        "type": "bar",
        "options": ["bar", "pie"],
        "why": "Test.",
        "x": "country",
        "y": "revenue",
    },
    "attempts": 1,
    "errors": [],
    "seconds": 1.5,
}


@pytest.fixture
def ask(monkeypatch):
    """Open the page, type a question and click the button. The API is fake."""

    def send(status_code=200, **changes):
        response = httpx.Response(status_code, json={**ANSWER, **changes})
        monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)
        page = AppTest.from_file(str(APP), default_timeout=30).run()
        page.text_input[0].input("Revenue per country?")
        return page.button[0].click().run()

    return send


def test_table_and_sql(ask):
    page = ask()
    assert not page.exception
    assert len(page.dataframe) == 1
    assert page.code[0].value == "select 1"


def test_single_number(ask):
    page = ask(columns=["revenue"], rows=[[8911425.904]], chart=None)
    assert page.metric[0].value == "8,911,425.90"
    assert len(page.dataframe) == 0


def test_not_answerable(ask):
    page = ask(status="not_answerable", sql=None, reason="No cost data.", columns=[], rows=[])
    assert "No cost data." in page.warning[0].value
    assert len(page.code) == 0


def test_failed(ask):
    assert len(ask(status="failed", columns=[], rows=[], chart=None).error) == 1


def test_api_error(ask):
    assert "Ollama" in ask(status_code=503, detail="Is Ollama running?").error[0].value


@pytest.mark.parametrize("options", [["bar", "pie"], ["line", "area", "bar"]])
def test_answer_stays_when_the_chart_type_changes(ask, options):
    page = ask(chart={**ANSWER["chart"], "type": options[0], "options": options})
    for choice in options:
        page = page.radio[0].set_value(choice).run()
        assert not page.exception
        assert len(page.dataframe) == 1


def test_page_starts_with_the_best_chart(ask):
    page = ask(chart={**ANSWER["chart"], "type": "pie"})
    assert page.radio[0].value == "pie"


@pytest.mark.parametrize("options", [["bar", "pie"], ["line", "area", "bar"]])
def test_charts_with_strange_column_names(ask, options):
    x, y = "strftime(sale_date, '%Y-%m')", "sum(total_revenue)"
    chart = {"type": options[0], "options": options, "why": "Test.", "x": x, "y": y}
    page = ask(columns=[x, y], rows=[["2011-01", 5.0], ["2011-02", 3.0]], chart=chart)
    for choice in options:
        page = page.radio[0].set_value(choice).run()
        assert not page.exception
