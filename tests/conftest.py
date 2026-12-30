import json
from types import SimpleNamespace

import duckdb
import pandas as pd
import pytest
from build_db import build

from sqlagent import config

RAW = pd.DataFrame(
    [
        ["1001", "85123A", "T-LIGHT HOLDER", 10, "10/3/11 9:00", 2.0, 1, "Germany"],
        ["1001", "POST", "POSTAGE", 1, "10/3/11 9:00", 5.0, 1, "Germany"],
        ["1002", "85123A", "T-LIGHT HOLDER", 5, "11/7/11 9:00", 2.0, 1, "Germany"],
        ["1003", "22423", "CAKESTAND", 3, "11/8/11 9:00", 10.0, 2, "France"],
        ["C1004", "22423", "CAKESTAND", -3, "11/9/11 9:00", 10.0, 2, "France"],
        ["1005", "22423", "CAKESTAND", 1, "11/9/11 9:00", 10.0, None, "France"],
    ],
    columns=[
        "Invoice", "StockCode", "Description", "Quantity",
        "InvoiceDate", "Price", "Customer ID", "Country",
    ],
)  # fmt: skip


@pytest.fixture(autouse=True)
def small_db(tmp_path, monkeypatch):
    """Every test gets its own tiny database."""
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        build(RAW, con)
    monkeypatch.setattr(config, "DB_PATH", str(path))


class FakeLLM:
    """Gives prepared replies instead of calling a real LLM, and remembers the messages."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, messages, **kwargs):
        self.calls.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        content = reply if isinstance(reply, str) else json.dumps(reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
