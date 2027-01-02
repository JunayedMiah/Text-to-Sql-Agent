"""Choose the best chart with simple rules. The LLM is not needed for this."""

import re
from datetime import date

from .database import QueryResult

MONTH = re.compile(r"\d{4}-\d{2}")

WISHES = {
    "pie": ["pie chart", "kreisdiagramm", "tortendiagramm"],
    "bar": ["bar chart", "balkendiagramm", "säulendiagramm"],
    "line": ["line chart", "liniendiagramm"],
    "area": ["area chart", "flächendiagramm"],
}
SHARE_WORDS = ["share", "percent", "proportion", "distribution", "anteil", "prozent", "verteilung"]


def make_chart(result: QueryResult, question: str = "", sql: str = "") -> dict | None:
    """Return the best chart, all charts that fit, and the reason. None if no chart fits."""
    if len(result.columns) != 2 or not 2 <= len(result.rows) <= 60:
        return None

    labels = [row[0] for row in result.rows]
    values = [row[1] for row in result.rows]
    if any(isinstance(v, bool) or not hasattr(v, "__float__") for v in values):
        return None

    question = question.lower()
    if all(is_time(label) for label in labels):
        options = ["line", "area", "bar"]
        best, why = "line", "The data has a time order, and a line shows the trend best."
    elif all(isinstance(label, str) for label in labels):
        options = ["bar", "pie"] if fits_pie(values) else ["bar"]
        best, why = "bar", "Bars are the easiest way to compare names."
        asks_for_share = any(word in question for word in SHARE_WORDS)
        if "pie" in options and asks_for_share and len(values) <= 6 and is_whole(sql):
            best, why = "pie", "The question asks for shares of a whole with only a few parts."
    else:
        return None

    for chart_type, words in WISHES.items():
        if chart_type in options and any(word in question for word in words):
            best, why = chart_type, "The question asks for this chart."

    x, y = result.columns
    return {"type": best, "options": options, "why": why, "x": x, "y": y}


def is_time(label: object) -> bool:
    return isinstance(label, date) or (isinstance(label, str) and bool(MONTH.fullmatch(label)))


def fits_pie(values: list) -> bool:
    return len(values) <= 10 and min(values) >= 0 and sum(values) > 0


def is_whole(sql: str) -> bool:
    """LIMIT and HAVING cut parts away, for example in a top 5."""
    return re.search(r"\b(limit|having)\b", sql.lower()) is None
