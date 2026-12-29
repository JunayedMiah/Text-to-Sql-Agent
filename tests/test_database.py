import duckdb
import pytest

from sqlagent import config
from sqlagent.database import UnsafeSQLError, get_schema, run_sql


def test_cleaning_removes_cancelled_and_anonymous_orders():
    assert run_sql("select count(*), sum(total_amount) from orders").rows == [(4, 65.0)]


def test_average_order_value_is_per_order_not_per_row():
    rows = run_sql("select avg_order_value from country_sales where country = 'Germany'").rows
    assert rows == [(17.5,)]  # (25 + 10) / 2 orders


def test_postage_is_not_a_product():
    assert run_sql("select count(*) from product_sales where stock_code = 'POST'").rows == [(0,)]


def test_schema_lists_the_columns():
    assert "total_amount DOUBLE" in get_schema()


def test_schema_with_and_without_comments():
    assert "count(distinct invoice)" in get_schema()
    assert "2011-11-08" in get_schema()
    assert "--" not in get_schema(with_comments=False)


@pytest.mark.parametrize(
    "sql",
    [
        "drop table orders",
        "delete from orders",
        "update orders set price = 0",
        "copy orders to 'stolen.csv'",
        "select 1; drop table orders",
        "",
    ],
)
def test_only_one_select_is_allowed(sql):
    with pytest.raises(UnsafeSQLError):
        run_sql(sql)
    assert run_sql("select count(*) from orders").rows == [(4,)]


def test_select_cannot_read_files(tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("password\n1234")
    with pytest.raises(duckdb.Error):
        run_sql(f"select * from read_csv('{secret.as_posix()}')")


def test_row_limit(monkeypatch):
    monkeypatch.setattr(config, "MAX_ROWS", 3)
    result = run_sql("select * from range(100)")
    assert len(result.rows) == 3
    assert result.truncated


def test_timeout_stops_a_slow_query(monkeypatch):
    monkeypatch.setattr(config, "TIMEOUT_S", 0.3)
    with pytest.raises(duckdb.InterruptException):
        run_sql("select sum(a.range * b.range) from range(1000000) a, range(1000000) b")
