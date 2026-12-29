"""Everything that touches the database: read teh schema and run SQL safely."""

import threading
from dataclasses import dataclass

import duckdb

from . import config


class UnsafeSQLError(Exception):
    """The SQL is not a single SELECT statement."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool


def connect() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(
        config.DB_PATH,
        read_only=True,
        config={"enable_external_access": "false", "lock_configuration": "true"},
    )


def get_schema(with_comments: bool = True) -> str:
    """Describe all tables as text, so that the LLM can read it ."""
    with connect() as con:
        tables = con.execute(
            "select table_name, comment from duckdb_tables() order by table_name"
        ).fetchall()
        columns = con.execute(
            "select table_name, column_name, data_type, comment from duckdb_columns() "
            "where not internal order by table_name, column_index"
        ).fetchall()
        first, last = con.execute(
            "select cast(min(invoice_date) as date), cast(max(invoice_date) as date) from orders"
        ).fetchone()

    lines = []
    for table, table_comment in tables:
        lines.append(f"TABLE {table}" + note(table_comment, with_comments))
        for column_table, column, data_type, comment in columns:
            if column_table == table:
                lines.append(f"   {column} {data_type}" + note(comment, with_comments))
    if with_comments:
        lines.append(f"The data covers {first} to {last}. Treat {last} as today.")
    return "\n".join(lines)


def note(comment: str | None, with_comments: bool) -> str:
    return f" -- {comment}" if comment and with_comments else ""


def run_sql(sql: str) -> QueryResult:
    """Run one SELECT statement wit ha row limit and a timeout."""
    with connect() as con:
        statements = con.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise UnsafeSQLError("Only one single SELECT statement is allowed.")

        timer = threading.Timer(config.TIMEOUT_S, con.interrupt)
        timer.start()
        try:
            cursor = con.execute(sql)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchmany(config.MAX_ROWS + 1)
        finally:
            timer.cancel()
    return QueryResult(columns, rows[: config.MAX_ROWS], len(rows) > config.MAX_ROWS)
