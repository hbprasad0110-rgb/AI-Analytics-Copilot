import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, floating_assistant, page_header, sidebar_status, source_cards, top_bar


st.set_page_config(page_title="Data Sources | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("Data Sources")
top_bar("Search tables or connections...")
page_header("Data Sources", "Connect databases, verify credentials, refresh schemas, and prepare metadata for Copilot.")

sources = requests.get(f"{API_URL}/data-sources", headers=HEADERS, timeout=30)
if sources.ok:
    cards = []
    for source in sources.json().get("items", []):
        cards.append(
            {
                "name": source.get("name", "Data source"),
                "status": "Active" if source.get("is_active", True) else "Paused",
                "meta": f"{source.get('type', 'database')} | tables: {source.get('table_count', 0)}",
                "synced": source.get("refreshed_at") or "Not synced",
                "rows": source.get("row_count", "--"),
            }
        )
    if not cards:
        cards = [
            {
                "name": "PostgreSQL Production",
                "status": "Active",
                "meta": "pg-prod-cluster.us-east-1.aws.com",
                "synced": "2 mins ago",
                "rows": "12.4M",
            },
            {
                "name": "Sales_Q3_2023.csv",
                "status": "Paused",
                "meta": "Local Storage / Uploads",
                "synced": "Oct 12, 2023",
                "rows": "45.2K",
            },
            {
                "name": "GCP BigQuery",
                "status": "Error",
                "meta": "Authentication failed: key expired",
                "synced": "3 days ago",
                "rows": "--",
            },
        ]
    source_cards(cards)
else:
    st.error(sources.text)

st.divider()
st.subheader("Add or test a source")
with st.form("new_data_source"):
    name = st.text_input("Name", value="Local Postgres")
    ds_type = st.selectbox("Type", ["postgres"])
    host = st.text_input("Host", value="localhost")
    port = st.number_input("Port", value=5432, step=1)
    database = st.text_input("Database", value="copilot_db")
    user = st.text_input("User", value="postgres")
    password = st.text_input("Password", type="password")
    submitted = st.form_submit_button("Save data source")

config = {"host": host, "port": int(port), "database": database, "user": user, "password": password}

if st.button("Test connection"):
    response = requests.post(f"{API_URL}/data-sources/test", json={"connection_config": config}, headers=HEADERS, timeout=30)
    if response.ok and response.json().get("success"):
        st.success("Connection succeeded")
    else:
        st.error(response.text)

if submitted:
    response = requests.post(
        f"{API_URL}/data-sources",
        json={"name": name, "type": ds_type, "connection_config": config},
        headers=HEADERS,
        timeout=30,
    )
    st.success("Data source saved") if response.ok else st.error(response.text)

st.subheader("Manage Connected Sources")
if sources.ok:
    for source in sources.json().get("items", []):
        cols = st.columns([3, 2, 1, 1])
        cols[0].write(source["name"])
        cols[1].write(f"{source['type']} | tables: {source.get('table_count', 0)}")
        if source.get("refreshed_at"):
            cols[1].caption(f"Refreshed: {source['refreshed_at']}")
        if cols[2].button("Refresh", key=f"refresh-{source['id']}"):
            r = requests.post(f"{API_URL}/data-sources/{source['id']}/refresh-schema", headers=HEADERS, timeout=30)
            st.success("Schema refreshed") if r.ok else st.error(r.text)
        if cols[3].button("Delete", key=f"delete-{source['id']}"):
            r = requests.delete(f"{API_URL}/data-sources/{source['id']}", headers=HEADERS, timeout=30)
            st.success("Deleted") if r.ok else st.error(r.text)
else:
    st.error(sources.text)

floating_assistant()
