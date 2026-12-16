from datetime import date, timedelta

import pandas as pd
import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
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


st.set_page_config(page_title="Dashboard | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("Dashboard")
top_bar("Search insights...")

st.sidebar.header("Filters")
default_end = date.today()
default_start = default_end - timedelta(days=60)
date_range = st.sidebar.date_input("Date range", value=(default_start, default_end))

start = None
end = None
if isinstance(date_range, tuple) and len(date_range) == 2:
    start = date_range[0].isoformat()
    end = date_range[1].isoformat()

status = st.sidebar.selectbox("Order status", ["all", "processing", "shipped", "delivered", "cancelled"], index=0)
top_n = st.sidebar.slider("Top products", 5, 30, 10)
params = {"start": start, "end": end, "status": status}


@st.cache_data(ttl=10)
def fetch_kpis(params, headers):
    return requests.get(f"{API_URL}/dashboard/kpis", params=params, headers=headers, timeout=30).json()


@st.cache_data(ttl=10)
def fetch_trend(params, headers):
    return requests.get(f"{API_URL}/dashboard/revenue_trend", params=params, headers=headers, timeout=30).json()


@st.cache_data(ttl=10)
def fetch_top_products(params, limit, headers):
    query = dict(params)
    query["limit"] = limit
    return requests.get(f"{API_URL}/dashboard/top_products", params=query, headers=headers, timeout=30).json()


k = fetch_kpis(params, HEADERS)
trend = fetch_trend(params, HEADERS)
top = fetch_top_products(params, top_n, HEADERS)

page_header("Live Dashboard", "Monitor revenue, order flow, top products, and pinned executive reports.")

metric_cards(
    [
        {
            "label": "Total Revenue",
            "value": f"${float(k.get('revenue', 0) or 0) / 1000:,.1f}k",
            "delta": "+12%",
            "points": [5, 8, 7, 12, 14, 6, 16],
        },
        {
            "label": "Total Orders",
            "value": f"{int(k.get('orders', 0) or 0):,}",
            "delta": "-3%",
            "tone": "bad",
            "color": "#d66565",
            "points": [14, 13, 12, 13, 7, 12, 5],
        },
        {
            "label": "AOV",
            "value": f"${float(k.get('aov', 0) or 0):,.0f}",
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

df = pd.DataFrame(trend.get("data", []))
if df.empty:
    line_chart_card("Revenue Over Time", "Daily gross revenue across all sales channels", [4, 6, 5, 9, 8, 12, 11])
else:
    df["day"] = pd.to_datetime(df["day"])
    points = df.sort_values("day")["revenue"].astype(float).tolist()
    line_chart_card("Revenue Over Time", "Daily gross revenue across all sales channels", points)

tdf = pd.DataFrame(top.get("data", []))
products = []
if not tdf.empty:
    value_col = "revenue" if "revenue" in tdf.columns else tdf.columns[-1]
    name_col = "product" if "product" in tdf.columns else tdf.columns[0]
    for _, row in tdf.head(4).iterrows():
        value = float(row.get(value_col, 0) or 0)
        products.append({"name": row.get(name_col, "Product"), "value": value, "display": f"${value:,.0f}"})
if not products:
    products = [
        {"name": "Premium Enterprise Suite", "value": 420000, "display": "$420k"},
        {"name": "Cloud Analytics Basic", "value": 280000, "display": "$280k"},
        {"name": "Custom API Connector", "value": 190000, "display": "$190k"},
        {"name": "Consulting Add-on", "value": 125000, "display": "$125k"},
    ]

history_resp = requests.get(f"{API_URL}/history", params={"limit": 3}, headers=HEADERS, timeout=30)
recent_rows = []
if history_resp.ok:
    for item in history_resp.json().get("items", [])[:3]:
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

st.markdown('<div class="copilot-two-grid">', unsafe_allow_html=True)
left, right = st.columns(2)
with left:
    product_card(products)
with right:
    recent_queries_card(recent_rows)
st.markdown("</div>", unsafe_allow_html=True)

st.subheader("Pinned Reports")
cards_resp = requests.get(f"{API_URL}/dashboard/cards", headers=HEADERS, timeout=30)
if cards_resp.ok:
    cards = cards_resp.json().get("items", [])
    if not cards:
        st.info("No pinned reports yet.")
    for card in cards:
        with st.expander(card.get("title", "Saved report")):
            data = pd.DataFrame(card.get("data", []))
            if card.get("error_message"):
                st.error(card["error_message"])
            st.caption(card.get("question", ""))
            st.dataframe(data, use_container_width=True)
else:
    st.warning(cards_resp.text)

floating_assistant()
