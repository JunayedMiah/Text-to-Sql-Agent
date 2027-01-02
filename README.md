# Text-to-SQL Analytics Agent

[![CI](https://github.com/JunayedMiah/Text-to-Sql-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/JunayedMiah/Text-to-Sql-Agent/actions/workflows/ci.yml)

Ask a question about an online shop in English or German. A **local LLM** writes the SQL, the
database runs it safely, and you get a table, a chart and the SQL to check.

Imagine you manage an online shop and need last month's sales numbers, but your data analyst is not
available today. Who do you ask? With this project you ask your question in plain language, and the
local LLM gets the answer from the database. You see the result, a chart and the SQL behind it.

![Customers per segment](docs/bar_chart.png)

It also understands German:

![A German question with a bar chart](docs/german_question.png)

## Results

Execution accuracy: the agent's SQL must return the same result as my reference SQL.

| | Dev (20 questions) | **Test (20 held-out questions)** | Time per question |
| --- | --- | --- | --- |
| Baseline: schema only, one attempt | 80 % | 35 % | 9 s |
| **Final: comments, examples, self-correction** | 80 % | **65 %** | 15 s |

I changed the prompt only after looking at dev mistakes, then froze it (tag `eval-v1`) and ran each
system once on the test questions.

## What went wrong, and why

6 of the 7 wrong test answers ran without any error, so the user only sees a wrong number.

| Mistake | Example |
| --- | --- |
| Counted rows instead of orders | 10.95 % instead of 10.18 % |
| Average of daily averages | 415.94 instead of 409.08 |
| Misread "ordered exactly once" as "bought one piece" | 7,198 instead of 1,493 |
| Counted all customers of a month instead of only new ones | 741 instead of 417 (January 2011) |

**What I learned:** a query that runs without an error can still give a wrong answer.
Self-correction only helps when the database reports an error. That is why the page always shows
the SQL, so a person can check how the number was calculated.

## How it works

```mermaid
flowchart LR
    A[Question] --> B[LLM writes SQL]
    B --> C{One single SELECT?}
    C -- no --> B
    C -- yes --> D[(DuckDB, read-only)]
    D -- error --> B
    D -- result --> E[Table, chart, SQL]
```

After an error the LLM sees the message and tries again, at most three times in total.

| Protection | What it stops |
| --- | --- |
| Only one SELECT statement | DROP, DELETE, two commands at once |
| Read-only connection | Any change to the data |
| No external access | Reading other files on the computer |
| 200 rows and 10 seconds | Huge results and endless queries |

## Run it

You need Python 3.12, Docker and [Ollama](https://ollama.com) with `ollama pull qwen2.5:7b`.

```bash
pip install -r requirements.txt -e .
mkdir -p data/raw
curl -L -o data/raw/online_retail_II.csv https://raw.githubusercontent.com/JunayedMiah/ecommerce_analytic_project/HEAD/data/online_retail_II.csv
python scripts/build_db.py
docker compose up --build
```

Then open http://localhost:8501.

## Limitations

- Only 20 test questions, each asked once. The LLM does not always give the same answer.
- Unclear questions lead to wrong answers. "More than 1 item" gave 18,254 customers, although the
  shop has only 4,338 ([screenshot](docs/unclear_question_wrong_answer.png)).
- The LLM sometimes writes a query that is too complicated, or forgets `GROUP BY`. Then it gives a
  wrong result, or no result after three attempts.

Data: [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii), UCI Machine Learning Repository.

## Author

**Md Junayed Miah** · M.Sc. Data Science, FAU Erlangen-Nürnberg
[LinkedIn](https://www.linkedin.com/in/md-junayed-miah/) · [GitHub](https://github.com/JunayedMiah)