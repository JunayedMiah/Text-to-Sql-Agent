"""REST API around the agent."""

from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from openai import APIConnectionError
from pydantic import BaseModel, Field

from .agent import Answer, SQLAgent
from .database import get_schema

app = FastAPI(title="Text-to-SQL Analytics Agent")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class AskResponse(BaseModel):
    status: str
    sql: str | None
    reason: str
    columns: list[str]
    rows: list[list]
    truncated: bool
    chart: dict | None
    attempts: int
    errors: list[str]
    seconds: float


@lru_cache
def get_agent() -> SQLAgent:
    return SQLAgent()


def get_status(answer: Answer) -> str:
    """Return "ok", "failed" or "not_answerable"."""
    if answer.result:
        status = "ok"
    elif len(answer.errors) == answer.attempts:
        status = "failed"
    else:
        status = "not_answerable"
    return status


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/schema")
def schema() -> dict:
    return {"schema": get_schema()}


@app.post("/ask")
def ask(body: Question, agent: SQLAgent = Depends(get_agent)) -> AskResponse:  # noqa: B008
    try:
        answer = agent.ask(body.question)
    except APIConnectionError as error:
        raise HTTPException(503, "The server is not reachable. Is ollama running?") from error

    result = answer.result
    return AskResponse(
        status=get_status(answer),
        sql=answer.sql,
        reason=answer.reason or "",
        columns=result.columns if result else [],
        rows=[list(row) for row in result.rows] if result else [],
        truncated=result.truncated if result else False,
        chart=answer.chart,
        attempts=answer.attempts,
        errors=answer.errors,
        seconds=answer.seconds,
    )
