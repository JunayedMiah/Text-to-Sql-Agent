from datetime import date, datetime
from decimal import Decimal

import pytest
from evaluate import clean, same_result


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
