import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, page_header, sidebar_status


st.set_page_config(page_title="Semantic Metrics | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status()
page_header("Semantic Metrics", "Define trusted metric expressions that guide SQL generation and reporting.")

with st.form("metric_form"):
    name = st.text_input("Name", placeholder="gross_revenue")
    expression = st.text_area("Expression", placeholder="SUM(order_items.quantity * order_items.price)")
    description = st.text_area("Description", placeholder="Revenue before discounts and refunds")
    submitted = st.form_submit_button("Save metric")

if submitted:
    response = requests.post(
        f"{API_URL}/semantic-metrics",
        json={"name": name, "expression": expression, "description": description},
        headers=HEADERS,
        timeout=30,
    )
    st.success("Metric saved") if response.ok else st.error(response.text)

response = requests.get(f"{API_URL}/semantic-metrics", headers=HEADERS, timeout=30)
if not response.ok:
    st.error(response.text)
    st.stop()

metrics = response.json().get("items", [])
if not metrics:
    st.info("No semantic metrics yet.")

for metric in metrics:
    with st.expander(metric["name"]):
        st.code(metric["expression"], language="sql")
        if metric.get("description"):
            st.write(metric["description"])
        if st.button("Delete", key=f"delete-metric-{metric['id']}"):
            delete_response = requests.delete(f"{API_URL}/semantic-metrics/{metric['id']}", headers=HEADERS, timeout=30)
            st.success("Deleted") if delete_response.ok else st.error(delete_response.text)
