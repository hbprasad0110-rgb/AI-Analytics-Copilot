import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, floating_assistant, page_header, report_cards, sidebar_status, top_bar


st.set_page_config(page_title="Saved Reports | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("Reports")
top_bar("Search reports, insights...")
page_header("Saved Reports", "Manage reusable answers, sharing, and dashboard pins for your workspace.")

response = requests.get(f"{API_URL}/reports", headers=HEADERS, timeout=30)
if not response.ok:
    st.error(response.text)
    st.stop()

reports = response.json().get("items", [])
if not reports:
    report_cards(
        [
            {
                "title": "Monthly Revenue Forecast",
                "question": "Project our revenue growth for the next 12 months based on current subscription trends.",
                "author": "Alex Rivera",
                "updated": "Last updated 2h ago",
                "tag": "REVENUE",
            },
            {
                "title": "Global User Heatmap",
                "question": "Where are our most active users located and what is the peak activity time per region?",
                "author": "Sarah Chen",
                "updated": "Last updated 5h ago",
                "tag": "ENGAGEMENT",
            },
            {
                "title": "Checkout Funnel Optimization",
                "question": "Show drop-off rates at each checkout step for mobile versus desktop users.",
                "author": "Jordan Taylor",
                "updated": "Last updated 1d ago",
                "tag": "PRODUCT",
            },
            {
                "title": "Customer LTV Analysis",
                "question": "Compare lifetime value of customers acquired through organic search versus paid campaigns.",
                "author": "Elena Rodriguez",
                "updated": "Last updated 3d ago",
                "tag": "MARKETING",
            },
        ]
    )
else:
    report_cards(
        [
            {
                "title": report.get("title", "Saved report"),
                "question": report.get("question", ""),
                "author": "Workspace",
                "updated": report.get("created_at", "Updated recently"),
                "tag": "REPORT",
            }
            for report in reports
        ]
    )

st.divider()
st.subheader("Report actions")
for report in reports:
    with st.expander(report["title"]):
        st.caption(report.get("question", ""))
        st.code(report.get("sql", ""), language="sql")
        cols = st.columns(3)
        if cols[0].button("Pin to dashboard", key=f"pin-{report['id']}"):
            r = requests.post(
                f"{API_URL}/dashboard/cards",
                json={"saved_report_id": report["id"]},
                headers=HEADERS,
                timeout=30,
            )
            st.success("Pinned") if r.ok else st.error(r.text)
        shared = cols[1].toggle("Shared", value=bool(report.get("is_shared")), key=f"share-{report['id']}")
        if shared != bool(report.get("is_shared")):
            r = requests.patch(
                f"{API_URL}/reports/{report['id']}/share",
                json={"is_shared": shared},
                headers=HEADERS,
                timeout=30,
            )
            st.success("Updated") if r.ok else st.error(r.text)
        if cols[2].button("Delete", key=f"delete-report-{report['id']}"):
            r = requests.delete(f"{API_URL}/reports/{report['id']}", headers=HEADERS, timeout=30)
            st.success("Deleted") if r.ok else st.error(r.text)

floating_assistant()
