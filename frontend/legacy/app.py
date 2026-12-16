from datetime import date, timedelta

import pandas as pd
import requests
import streamlit as st

from auth_helpers import DEMO_ACCESS_TOKEN, get_api_url, get_auth_headers, get_demo_credentials
from ui_helpers import (
    apply_theme,
    floating_assistant,
    line_chart_card,
    metric_cards,
    page_header,
    product_card,
    recent_queries_card,
    sidebar_status,
    top_bar,
)


st.set_page_config(page_title="Analytix AI", layout="wide", initial_sidebar_state="expanded")
apply_theme()

if not st.session_state.get("access_token"):
    demo = get_demo_credentials()
    st.session_state["access_token"] = DEMO_ACCESS_TOKEN
    st.session_state["demo_authenticated"] = True
    st.session_state["user_email"] = demo["email"]

API_URL = get_api_url()
HEADERS = get_auth_headers()

sidebar_status("Dashboard")
top_bar("Search insights...")
page_header("Dashboard", "Enterprise analytics workspace for revenue, orders, queries, and reports.")

default_end = date.today()
default_start = default_end - timedelta(days=60)
params = {"start": default_start.isoformat(), "end": default_end.isoformat(), "status": "all"}


@st.cache_data(ttl=10)
def fetch_json(path: str, query: dict | None = None, headers: dict | None = None):
    response = requests.get(f"{API_URL}{path}", params=query or {}, headers=headers or {}, timeout=30)
    if not response.ok:
        return {}
    return response.json()


kpis = fetch_json("/dashboard/kpis", params, HEADERS)
trend = fetch_json("/dashboard/revenue_trend", params, HEADERS)
top = fetch_json("/dashboard/top_products", {**params, "limit": 8}, HEADERS)

metric_cards(
    [
        {
            "label": "Total Revenue",
            "value": f"${float(kpis.get('revenue', 0) or 0) / 1000:,.1f}k",
            "delta": "+12%",
            "points": [5, 8, 7, 12, 14, 6, 16],
        },
        {
            "label": "Total Orders",
            "value": f"{int(kpis.get('orders', 0) or 0):,}",
            "delta": "-3%",
            "tone": "bad",
            "color": "#d66565",
            "points": [14, 13, 12, 13, 7, 12, 5],
        },
        {
            "label": "AOV",
            "value": f"${float(kpis.get('aov', 0) or 0):,.0f}",
            "delta": "+5%",
            "points": [7, 7.5, 8.5, 10, 9, 12],
        },
        {
            "label": "Success Rate",
            "value": "99.2%",
            "delta": "+0.1%",
            "points": [10, 10.1, 10.2, 10.4, 10.5],
        },
    ]
)

trend_df = pd.DataFrame(trend.get("data", []))
if trend_df.empty:
    revenue_points = [4, 6, 5, 9, 8, 12, 11]
else:
    trend_df["day"] = pd.to_datetime(trend_df["day"])
    revenue_points = trend_df.sort_values("day")["revenue"].astype(float).tolist()
line_chart_card("Revenue Over Time", "Daily gross revenue across all sales channels", revenue_points)

top_df = pd.DataFrame(top.get("data", []))
products = []
if not top_df.empty:
    value_col = "revenue" if "revenue" in top_df.columns else top_df.columns[-1]
    name_col = "product" if "product" in top_df.columns else top_df.columns[0]
    for _, row in top_df.head(4).iterrows():
        value = float(row.get(value_col, 0) or 0)
        products.append({"name": row.get(name_col, "Product"), "value": value, "display": f"${value:,.0f}"})
if not products:
    products = [
        {"name": "Premium Enterprise Suite", "value": 420000, "display": "$420k"},
        {"name": "Cloud Analytics Basic", "value": 280000, "display": "$280k"},
        {"name": "Custom API Connector", "value": 190000, "display": "$190k"},
        {"name": "Consulting Add-on", "value": 125000, "display": "$125k"},
    ]

history = fetch_json("/history", {"limit": 3}, HEADERS)
recent_rows = []
for item in history.get("items", [])[:3]:
    recent_rows.append(
        {
            "question": item.get("question", "AI query"),
            "status": item.get("status", "success"),
            "time": item.get("created_at", "Recent"),
        }
    )
if not recent_rows:
    recent_rows = [
        {"question": "Sales by region last month", "status": "success", "time": "2m ago"},
        {"question": "User retention Q3", "status": "success", "time": "15m ago"},
        {"question": "Churn risk analysis", "status": "error", "time": "1h ago"},
    ]

left, right = st.columns(2)
with left:
    product_card(products)
with right:
    recent_queries_card(recent_rows)

floating_assistant()
