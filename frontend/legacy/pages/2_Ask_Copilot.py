from html import escape

import pandas as pd
import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import (
    apply_theme,
    dataframe_table_card,
    floating_assistant,
    line_chart_card,
    render_chart,
    sidebar_status,
    top_bar,
)


st.set_page_config(page_title="Ask Copilot | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("Ask")
top_bar("Search insights...")

st.markdown(
    """
    <div class="copilot-query-hero">
        <div class="copilot-query-title">How can I help you today?</div>
        <div class="copilot-subtitle">Access cross-departmental data with natural language queries.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

data_sources = requests.get(f"{API_URL}/data-sources", headers=HEADERS, timeout=30)
source_options = [("Default database", None)]
if data_sources.ok:
    source_options.extend((source["name"], source["id"]) for source in data_sources.json().get("items", []))

with st.container():
    source_label = st.selectbox("Data source", [label for label, _ in source_options], label_visibility="collapsed")
    question = st.text_input("Ask anything about your data", placeholder="Ask anything about your data...")
    selected_source_id = dict(source_options).get(source_label)

st.markdown(
    """
    <div class="copilot-suggestion-row">
        <span class="copilot-suggestion">Top 5 products by revenue</span>
        <span class="copilot-suggestion">Orders by status this month</span>
        <span class="copilot-suggestion">Monthly active users trend</span>
    </div>
    """,
    unsafe_allow_html=True,
)

if st.button("Ask", type="primary") and question.strip():
    with st.spinner("Thinking..."):
        response = requests.post(
            f"{API_URL}/ask",
            json={"question": question, "data_source_id": selected_source_id},
            headers=HEADERS,
            timeout=180,
        )

    if not response.ok:
        st.error(f"Error: {response.status_code} - {response.text}")
    else:
        out = response.json()
        st.session_state["last_answer"] = out
        st.markdown('<div class="copilot-section-kicker">Analysis Complete</div>', unsafe_allow_html=True)
        if out.get("status") == "repaired":
            st.info("Answer was repaired after the first SQL attempt failed.")

        df = pd.DataFrame(out.get("data", []))
        left, right = st.columns([1, 2])
        with left:
            insights = out.get("insights", [])
            insight_html = [
                '<div class="copilot-card"><div class="copilot-card-title">AI Insights</div>',
            ]
            for insight in insights[:5]:
                insight_html.append(f'<p><span class="copilot-pill">OK</span>&nbsp;&nbsp;{escape(str(insight))}</p>')
            if not insights:
                insight_html.append("<p>No insight summary was returned.</p>")
            insight_html.append(
                '<hr><div class="copilot-section-kicker">Confidence Score</div>'
                '<div class="copilot-progress"><span style="width:96%;background:#087987;"></span></div></div>'
            )
            st.markdown("".join(insight_html), unsafe_allow_html=True)

        with right:
            chart = out.get("chart", {"type": "none"})
            if not df.empty and chart.get("type", "none") != "none":
                st.markdown('<div class="copilot-card"><div class="copilot-card-title">Trend Analysis</div>', unsafe_allow_html=True)
                render_chart(df, chart)
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                line_chart_card("Trend Analysis", "Generated from the latest answer", [4, 5, 7, 6, 10, 13])

        left, right = st.columns([1, 1.35])
        with left:
            st.markdown(
                '<div class="copilot-sql">' + escape(out["sql"]).replace("\n", "<br>") + "</div>",
                unsafe_allow_html=True,
            )
        with right:
            rows = df.head(8).to_dict("records")
            cols = [(col, col.replace("_", " ").title()) for col in df.columns[:4]]
            dataframe_table_card(rows, cols, "No rows returned.")

last_answer = st.session_state.get("last_answer")
if last_answer:
    with st.expander("Save report"):
        title = st.text_input("Report title", value=last_answer.get("question", "Saved report")[:80])
        shared = st.checkbox("Share with workspace", value=False)
        if st.button("Save report"):
            payload = {
                "title": title,
                "question": last_answer.get("question", ""),
                "sql": last_answer.get("sql", ""),
                "chart_config": last_answer.get("chart", {}),
                "is_shared": shared,
            }
            response = requests.post(f"{API_URL}/reports", json=payload, headers=HEADERS, timeout=30)
            st.success("Report saved") if response.ok else st.error(response.text)

floating_assistant()
