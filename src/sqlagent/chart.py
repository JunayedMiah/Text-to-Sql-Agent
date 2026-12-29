"""Choose a chart with simple rules. The LLM is not needed for this."""

import re
from datetime import date

from .database import QueryResult

MONTH = re.compile(r"\d{4}-\d{2}")


def make_chart(result: QueryResult) -> dict | None:
    """Return the chart type and its two columns, or None if a chart makes no sense."""
    if len(result.columns) != 2 or not 2 <= len(result.rows) <= 60:
        return None

    labels = [row[0] for row in result.rows]
    values = [row[1] for row in result.rows]
    if any(isinstance(v, bool) or not hasattr(v, "__float__") for v in values):
        return None

    x, y = result.columns
    if all(is_time(label) for label in labels):
        return {"type": "line", "x": x, "y": y}
    if all(isinstance(label, str) for label in labels):
        return {"type": "bar", "x": x, "y": y}
    return None


def is_time(label: object) -> bool:
    return isinstance(label, date) or (isinstance(label, str) and bool(MONTH.fullmatch(label)))
