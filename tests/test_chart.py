from datetime import date

import pytest

from sqlagent.chart import make_chart
from sqlagent.database import QueryResult


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([("Germany", 5.0), ("France", 3.0)], "bar"),
        ([(date(2011, 1, 1), 5), (date(2011, 1, 2), 3)], "line"),
        ([("2011-01", 5.0), ("2011-02", 3.0)], "line"),
        ([("Germany", 5.0)], None),
        ([(17850, 5.0), (13047, 3.0)], None),
        ([("Germany", "x"), ("France", "y")], None),
    ],
)
def test_chart_rules(rows, expected):
    chart = make_chart(QueryResult(["a", "b"], rows, False))
    assert (chart["type"] if chart else None) == expected


SHARES = QueryResult(["country", "orders"], [("Germany", 5), ("France", 3)], False)
MONTHS = QueryResult(["month", "revenue"], [("2011-01", 5.0), ("2011-02", 3.0)], False)


@pytest.mark.parametrize(
    ("result", "question", "sql", "expected"),
    [
        (SHARES, "Orders per country?", "", "bar"),
        (SHARES, "What share of orders has each country?", "", "pie"),
        (SHARES, "Wie ist die Verteilung der Bestellungen?", "", "pie"),
        (SHARES, "Share of the top 2 countries?", "select ... limit 2", "bar"),
        (SHARES, "Orders per country as a pie chart", "", "pie"),
        (MONTHS, "Revenue per month as a bar chart", "", "bar"),
        (MONTHS, "Revenue per month as a pie chart", "", "line"),
    ],
)
def test_best_chart_for_the_question(result, question, sql, expected):
    assert make_chart(result, question, sql)["type"] == expected


def test_no_pie_for_negative_numbers():
    result = QueryResult(["country", "profit"], [("Germany", 5), ("France", -3)], False)
    assert make_chart(result, "Share per country as a pie chart")["options"] == ["bar"]
