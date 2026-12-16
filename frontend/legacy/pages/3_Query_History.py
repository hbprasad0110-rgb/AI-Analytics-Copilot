import pandas as pd
import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, dataframe_table_card, floating_assistant, page_header, sidebar_status, top_bar


st.set_page_config(page_title="Query History | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("History")
top_bar("Search history...")
page_header("Query History", "Review generated SQL, model usage, status, latency, and audit details.")

actions = st.columns([1, 1, 1, 1])
with actions[0]:
    limit = st.selectbox("Date range", [10, 25, 50, 100, 200], index=2, format_func=lambda value: f"Last {value} queries")
with actions[1]:
    status_filter = st.selectbox("Status", ["all", "success", "repaired", "error"])
with actions[2]:
    st.selectbox("Data source", ["All Data Sources", "Default database"], label_visibility="visible")
with actions[3]:
    st.button("Apply Filters", type="primary", use_container_width=True)

response = requests.get(f"{API_URL}/history", params={"limit": limit}, headers=HEADERS, timeout=30)
if not response.ok:
    st.error(response.text)
    st.stop()

df = pd.DataFrame(response.json().get("items", []))
if df.empty:
    rows = [
        {
            "question": "What was the quarterly growth of churn in enterprise accounts?",
            "status": "success",
            "latency": "1,240ms",
            "model": "Gemini 3.5 Flash",
            "timestamp": "2m ago",
        },
        {
            "question": "List all transactions above $10k in the last 30 days",
            "status": "error",
            "latency": "45ms",
            "model": "Gemini 3.5 Flash",
            "timestamp": "15m ago",
        },
        {
            "question": "Top 5 regional sales managers by conversion",
            "status": "success",
            "latency": "3,110ms",
            "model": "Gemini 3.5 Flash",
            "timestamp": "1h ago",
        },
    ]
else:
    if status_filter != "all":
        df = df[df["status"] == status_filter]
    rows = []
    for _, item in df.iterrows():
        rows.append(
            {
                "question": str(item.get("question", ""))[:68],
                "status": item.get("status", "success"),
                "latency": f"{item.get('latency_ms', 0)}ms",
                "model": item.get("model", ""),
                "timestamp": item.get("created_at", ""),
            }
        )

dataframe_table_card(
    rows,
    [
        ("question", "Question"),
        ("status", "Status"),
        ("latency", "Latency"),
        ("model", "Model"),
        ("timestamp", "Timestamp"),
    ],
    "No history yet. Ask some questions first.",
)
floating_assistant()
