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
