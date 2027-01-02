"""Streamlit page: ask a question, see the table, the chart and the SQL."""

import os

import altair as alt
import httpx
import pandas as pd
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")


def call_api(question: str) -> dict:
    """Send the question to the API. Show an error and stop if that fails."""
    try:
        response = httpx.post(f"{API_URL}/ask", json={"question": question}, timeout=600)
    except httpx.HTTPError:
        st.error("The API is not reachable. Start it first.")
        st.stop()
    if response.status_code != 200:
        st.error(f"The API answered with an error: {response.json()['detail']}")
        st.stop()
    return response.json()


def draw_chart(table: pd.DataFrame, chart: dict) -> None:
    """Start with the best chart. The user can switch to the others that fit."""
    x, y, options = chart["x"], chart["y"], chart["options"]
    choice = st.radio(
        "Chart type",
        options,
        index=options.index(chart["type"]),
        format_func=str.capitalize,
        horizontal=True,
    )
    if choice == chart["type"]:
        st.caption(f"Chosen automatically: {chart['why']}")

    # Names like sum(revenue) break the charts, so use simple names and set the labels extra
    data = pd.DataFrame({"name": table[x], "value": table[y]})
    if choice == "line":
        st.line_chart(data, x="name", y="value", x_label=x, y_label=y)
    elif choice == "area":
        st.area_chart(data, x="name", y="value", x_label=x, y_label=y)
    elif choice == "pie":
        draw_pie(data)
    elif "line" in options:
        st.bar_chart(data, x="name", y="value", x_label=x, y_label=y)
    else:
        st.bar_chart(
            data, x="name", y="value", x_label=x, y_label=y, horizontal=True, sort="-value"
        )


def draw_pie(data: pd.DataFrame) -> None:
    """Draw a pie chart. Every label also shows the share in percent."""
    share = 100 * data["value"] / data["value"].sum()
    data = data.assign(part=data["name"] + " (" + share.round(1).astype(str) + " %)")
    data = data.sort_values("value", ascending=False)
    pie = (
        alt.Chart(data)
        .mark_arc()
        .encode(
            theta="value:Q",
            order=alt.Order("value:Q", sort="descending"),
            color=alt.Color("part:N", sort=list(data["part"]), title=None).legend(labelLimit=300),
            tooltip=["name", "value"],
        )
    )
    st.altair_chart(pie)
    st.caption("The percentages refer only to the rows in this result.")


def show_result(answer: dict) -> None:
    """Show one number, or a chart with a table."""
    table = pd.DataFrame(answer["rows"], columns=answer["columns"]).round(2)

    if table.shape == (1, 1):
        value = answer["rows"][0][0]
        if isinstance(value, float):
            value = f"{value:,.2f}"
        st.metric(answer["columns"][0], value)
        return

    chart = answer["chart"]
    if chart:
        if "line" in chart["options"]:  # data with a time order
            table = table.sort_values(chart["x"])
        draw_chart(table, chart)

    st.dataframe(table, hide_index=True)
    if answer["truncated"]:
        st.info("Only the first 200 rows are shown.")


def show_answer(answer: dict) -> None:
    if answer["status"] == "ok":
        show_result(answer)
    elif answer["status"] == "not_answerable":
        st.warning(f"This data cannot answer the question. {answer['reason']}")
    else:
        st.error("No working SQL found. Try to ask the question in a different way.")

    if answer["sql"]:
        if answer["status"] == "ok":
            st.write("please check the SQL before you use the result:")
        else:
            st.write("This SQL did not work:")
        st.code(answer["sql"], language="sql", wrap_lines=True)
    st.caption(f"{answer['attempts']} attempt(s), {answer['seconds']} seconds")


st.set_page_config(page_title="Ask your shop data", page_icon=":bar_chart:")
st.title("Ask your shop data")
st.caption("Online Retail II, December 2010 to December 2011. Questions in English or German.")

question = st.text_input("Your question", placeholder="Which 5 countries have the highest revenue?")

if st.button("Ask", type="primary") and question:
    st.session_state.pop("last", None)
    with st.spinner("Writing and running SQL. This can take a minute."):
        st.session_state["last"] = {"question": question, "answer": call_api(question)}

# Streamlit runs this file again after every click, so the answer must be remembered
if "last" in st.session_state:
    last = st.session_state["last"]
    st.write(f"**{last['question']}**")
    show_answer(last["answer"])
