from pathlib import Path
from datetime import datetime, timezone
from dotenv import dotenv_values
import json
import time
import os

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import page_header
from src.ai.assistant_graph import CommerceIQAssistant


ROOT = Path(__file__).resolve().parents[2]

EXAMPLE_QUESTIONS = {
    "Executive KPIs": (
        "What are the total orders, delivered orders "
        "and delivered GMV across the entire dataset?"
    ),
    "Top categories": (
        "Show the top 10 product categories "
        "by delivered GMV."
    ),
    "Monthly sales": (
        "Show monthly delivered GMV from "
        "January 2017 to August 2018."
    ),
    "Geographic performance": (
        "Show the top 10 customer states "
        "by delivered GMV."
    ),
    "Delivery performance": (
        "Show delivery delay groups and their "
        "average review scores."
    ),
    "Customer segmentation": (
        "Show customer segments with customer count "
        "and total monetary value."
    ),
    "KPI definition": (
        "How is delivered GMV defined and "
        "why is it not the same as profit?"
    ),
    "Forecast evaluation": (
        "Explain the sales forecasting model "
        "evaluation and limitations."
    ),
    "Delivery risk model": (
        "Show the delivery risk model evaluation "
        "and limitations."
    ),
    "Anomaly detection": (
        "Show the anomaly detection model "
        "methodology and evaluation."
    )
}


@st.cache_resource(show_spinner=False)
def get_assistant():

    return CommerceIQAssistant()


def usage_summary(result):

    usage = result.get("usage", [])

    return {
        "input": sum(
            item.get("promptTokenCount", 0) or 0
            for item in usage
        ),
        "output": sum(
            item.get("candidatesTokenCount", 0) or 0
            for item in usage
        ),
        "total": sum(
            item.get("totalTokenCount", 0) or 0
            for item in usage
        )
    }


def numeric_dataframe(df):

    converted = df.copy()

    for column in converted.columns:

        if pd.api.types.is_numeric_dtype(
            converted[column]
        ):
            continue

        numeric = pd.to_numeric(
            converted[column],
            errors="coerce"
        )

        if (
            converted[column].notna().any()
            and numeric.notna().sum()
            == converted[column].notna().sum()
        ):
            converted[column] = numeric

    return converted


def render_visualization(df, key):

    if len(df) < 2:
        return

    chart_df = numeric_dataframe(df)

    numeric_columns = [
        column
        for column in chart_df.columns
        if pd.api.types.is_numeric_dtype(
            chart_df[column]
        )
        and not pd.api.types.is_bool_dtype(
            chart_df[column]
        )
    ]

    dimension_columns = [
        column
        for column in chart_df.columns
        if column not in numeric_columns
    ]

    if not numeric_columns or not dimension_columns:
        return

    st.markdown("#### Explore results")

    c1, c2, c3 = st.columns(3)

    with c1:

        x = st.selectbox(
            "Dimension",
            dimension_columns,
            key=f"{key}_x"
        )

    with c2:

        y = st.selectbox(
            "Metric",
            numeric_columns,
            key=f"{key}_y"
        )

    with c3:

        chart_type = st.selectbox(
            "Chart type",
            ["Bar", "Line", "Scatter"],
            key=f"{key}_chart"
        )

    plot_data = chart_df.copy()

    if chart_type == "Line":

        plot_data = plot_data.sort_values(x)

        fig = px.line(
            plot_data,
            x=x,
            y=y,
            markers=True
        )

    elif chart_type == "Scatter":

        fig = px.scatter(
            plot_data,
            x=x,
            y=y
        )

    else:

        fig = px.bar(
            plot_data,
            x=y,
            y=x,
            orientation="h",
            color_discrete_sequence=["#38BDF8"]
        )

    horizontal = chart_type == "Bar"

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=min(900, max(360, len(plot_data) * 28))
        if horizontal else 380,
        margin=dict(l=20, r=25, t=25, b=45),
        xaxis_title=(y if horizontal else x)
        .replace("_", " ").title(),
        yaxis_title=(x if horizontal else y)
        .replace("_", " ").title()
    )

    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)

    if horizontal:
        fig.update_yaxes(autorange="reversed")

    st.plotly_chart(
        fig,
        width="stretch",
        key=f"{key}_figure"
    )


def render_result(message):

    result = message["result"]
    key = result.get("request_id", message["id"])
    status = result.get("status", "unknown")

    if status == "success":

        answer = str(result.get("answer") or "")

        for line in answer.splitlines():
            if line.strip():
                st.write(line)

    elif status in {"unsupported", "no_evidence"}:

        st.warning(result.get("answer", ""))

    else:

        st.error(result.get(
            "answer",
            "The request could not be completed."
        ))

    payload = result.get("result") or {}
    intent = result.get("intent")

    if status == "success" and intent == "analytics":

        rows = payload.get("rows", [])

        if rows:

            df = pd.DataFrame(rows)

            st.markdown("#### Verified query results")

            st.dataframe(
                df,
                width="stretch",
                hide_index=True,
                key=f"{key}_table"
            )

            if payload.get("possibly_truncated"):

                st.warning(
                    "The result reached the configured "
                    "row limit and may be incomplete."
                )

            st.download_button(
                "Download results CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name="commerceiq_ai_results.csv",
                mime="text/csv",
                key=f"{key}_csv"
            )

            render_visualization(df, key)

        with st.expander("Generated SQL and data source"):

            st.code(
                result.get("sql", ""),
                language="sql"
            )

            st.write(
                "Source:",
                payload.get("source_view", "Unknown")
            )

            st.write(
                "Query ID:",
                payload.get("query_id", "Unavailable")
            )

            st.write(
                "SQL execution time:",
                payload.get("execution_seconds"),
                "seconds"
            )

    elif status == "success" and intent == "knowledge":

        with st.expander("Retrieved knowledge references"):

            for source in payload.get("sources", []):

                st.markdown(
                    f"**{source.get('title', 'Source')}**"
                )

                st.caption(source.get("source", ""))

                st.write(source.get("text", ""))

                st.write(
                    "Retrieval score:",
                    source.get("score", "Unavailable")
                )

                st.divider()

    elif (
        status == "success"
        and intent == "model_information"
    ):

        st.warning(
            "Historical experimental ML results. "
            "Not approved for production decisions."
        )

        with st.expander(
            "Model evaluation report",
            expanded=True
        ):

            st.json(payload.get("metadata", payload))

        st.download_button(
            "Download model report",
            data=json.dumps(
                payload,
                indent=2,
                default=str
            ),
            file_name="commerceiq_model_report.json",
            mime="application/json",
            key=f"{key}_model_download"
        )

    usage = usage_summary(result)

    with st.expander("Execution trace and monitoring"):

        st.code(
            " -> ".join(result.get("trace", [])),
            language="text"
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Input tokens",
            usage["input"]
        )

        c2.metric(
            "Output tokens",
            usage["output"]
        )

        c3.metric(
            "Total tokens",
            usage["total"]
        )

        c4.metric(
            "Response time",
            f"{message['elapsed']:.2f}s"
        )

        st.write("Intent:", intent or "Unknown")

        st.write(
            "SQL planning attempts:",
            result.get("attempts", 0)
        )

        st.caption(
            f"Request ID: {result.get('request_id', 'Unavailable')}"
        )


def render(filters=None):

    page_header(
        "AI Business Assistant",
        "Natural-language analytics powered by Gemini, "
        "LangGraph, MCP and secure PostgreSQL."
    )

    st.info(
        "Historical Brazilian e-commerce dataset. "
        "Monetary values are in BRL. "
        "The assistant queries approved aggregate views. "
        "Global dashboard filters are not automatically "
        "applied: include dates and states in your question."
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Approved AI views", "19")
    c2.metric("MCP tools", "4")
    c3.metric("Database access", "Read-only")

    configured_model = os.getenv("AI_MODEL") or dotenv_values(
        ROOT / ".env.ai"
    ).get("AI_MODEL") or "Not configured"

    st.caption(
        f"Model: {configured_model} | "
        "Orchestration: LangGraph | "
        "Retrieval: TF-IDF knowledge base"
    )

    public = os.getenv("COMMERCEIQ_PUBLIC") == "1"
    if public:
        st.caption("Public AI: up to 3 questions per session-hour; shared budget of 4 provider calls/minute and 30/day, including retries. Provider free quota may be lower.")
        if not os.getenv("GEMINI_API_KEY"):
            st.warning("Live Gemini has not been configured for this deployment.")
            return
    if "commerceiq_ai_messages" not in st.session_state:

        st.session_state.commerceiq_ai_messages = []

    if "commerceiq_ai_pending" not in st.session_state:

        st.session_state.commerceiq_ai_pending = None

    with st.expander(
        "Suggested business questions",
        expanded=not bool(
            st.session_state.commerceiq_ai_messages
        )
    ):

        columns = st.columns(2)

        for index, (label, question) in enumerate(
            EXAMPLE_QUESTIONS.items()
        ):

            with columns[index % 2]:

                if st.button(
                    label,
                    key=f"ai_example_{index}",
                    width="stretch"
                ):

                    st.session_state.commerceiq_ai_pending = (
                        question
                    )

    st.caption(
        "Each question is processed independently. "
        "The latest 30 messages are displayed for reference but are "
        "not sent as conversational memory. "
        "Questions and approved schema/context may be "
        "sent to the configured Gemini API. "
        "Do not enter credentials or personal information."
    )

    if st.button(
        "Clear conversation",
        key="commerceiq_ai_clear"
    ):

        st.session_state.commerceiq_ai_messages = []
        st.session_state.commerceiq_ai_pending = None

        st.rerun()

    for message in st.session_state.commerceiq_ai_messages:

        with st.chat_message("user"):

            st.write(message["question"])

        with st.chat_message("assistant"):

            render_result(message)

    typed_question = st.chat_input(
        "Ask a historical business question...",
        max_chars=2000,
        key="commerceiq_ai_input"
    )

    question = (
        typed_question
        or st.session_state.commerceiq_ai_pending
    )

    if question:

        st.session_state.commerceiq_ai_pending = None

        if public:
            now = time.time()
            recent = [t for t in st.session_state.get("public_ai_times", []) if t > now - 3600]
            if len(recent) >= 3:
                st.warning("This session has reached its hourly AI question limit.")
                return
            st.session_state.public_ai_times = recent + [now]

        with st.chat_message("user"):

            st.write(question)

        with st.chat_message("assistant"):

            start = time.perf_counter()

            with st.spinner(
                "Retrieving context, planning and "
                "validating your request..."
            ):

                try:

                    result = get_assistant().ask(question)

                except Exception:

                    result = {
                        "status": "error",
                        "answer": (
                            "The assistant is temporarily unavailable. "
                            "The public quota or service availability may be limiting requests."
                        ),
                        "trace": [],
                        "usage": []
                    }

            message = {
                "id": str(time.time_ns()),
                "question": question,
                "result": result,
                "elapsed": round(
                    time.perf_counter() - start, 3
                ),
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            st.session_state.commerceiq_ai_messages.append(
                message
            )

            st.session_state.commerceiq_ai_messages = (
                st.session_state.commerceiq_ai_messages[-30:]
            )

            st.rerun()
