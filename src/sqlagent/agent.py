"""The agent: question -> SQL -> run -> if it fails, show the error to the LLM and try again"""

import json
import time
from dataclasses import dataclass, field

import duckdb
from openai import OpenAI

from . import config
from .chart import make_chart
from .database import QueryResult, UnsafeSQLError, get_schema, run_sql

SYSTEM_PROMPT = """You translate questions about an online shop into DuckDB SQL.
The question can be in English or German.

Database:
{schema}

Rules:
- Write exactly one SELECT statement. Never change data.
- Return only the columns the question asks for, in the order it asks for them.
- Give every calculated column a short name with AS.
- Use only the tables and columns listed above.
- If the tables do not contain the needed information, set "sql" to null and give the reason.
- If one table already has the answer, use only that table. Join only when it is really needed.
- Write a month as text with strftime(date_column, '%Y-%m')

Examples:
Question: Which day had the fewest orders? Return only the date.
{{"reason": "daily_sales has total_orders for each day", "sql": "SELECT sale_date FROM daily_sales ORDER BY total_orders LIMIT 1"}}
Question: How many items did At Risk customers buy in May 2011?
{{"reason": "orders has quantity and date, customer_segments has the segment, so join them", "sql": "SELECT SUM(o.quantity) AS items FROM orders o JOIN customer_segments s ON o.customer_id = s.customer_id WHERE s.customer_segment = 'At Risk' AND strftime(o.invoice_date, '%Y-%m') = '2011-05'"}}
Question: How many employees do we have?
{{"reason": "no table contains employees", "sql": null}}

Answer only with JSON, like in the examples. First the reason, then the SQL."""  # noqa: E501


@dataclass
class Answer:
    question: str
    sql: str | None = None
    reason: str = ""
    result: QueryResult | None = None
    chart: dict | None = None
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    seconds: float = 0.0


class SQLAgent:
    def __init__(self, client=None, max_attempts: int | None = None, with_comments: bool = True):
        # Tests pass in a fake client, so they need no real LLM
        self.client = client or OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
        self.max_attempts = max_attempts or config.MAX_ATTEMPTS
        self.system_prompt = SYSTEM_PROMPT.format(schema=get_schema(with_comments))

    def ask(self, question: str) -> Answer:
        answer = Answer(question)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": question},
        ]
        start = time.perf_counter()

        for attempt in range(1, self.max_attempts + 1):
            answer.attempts = attempt
            reply = self.call_llm(messages)
            try:
                data = json.loads(reply)
                answer.sql, answer.reason = data["sql"], data.get("reason", "")
                if answer.sql is not None:
                    answer.result = run_sql(answer.sql)
                    answer.chart = make_chart(answer.result, question, answer.sql)
                break
            except (ValueError, KeyError, TypeError, UnsafeSQLError, duckdb.Error) as error:
                message = f"{type(error).__name__}: {error}"
                answer.errors.append(message)
                messages.append({"role": "assistant", "content": reply})
                messages.append(
                    {"role": "user", "content": f"That failed: {message}\nFix it. Only JSON."}
                )
        answer.seconds = round(time.perf_counter() - start, 1)
        return answer

    def call_llm(self, messages: list[dict]) -> str:
        response = self.client.chat.completions.create(
            model=config.LLM_MODEL,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,
        )
        return response.choices[0].message.content or ""
