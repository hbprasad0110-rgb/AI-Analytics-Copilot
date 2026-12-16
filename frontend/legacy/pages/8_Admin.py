import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, dataframe_table_card, floating_assistant, page_header, sidebar_status, top_bar


st.set_page_config(page_title="Admin | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status("Settings")
top_bar("Search settings...")
page_header("Settings", "Manage your organization and team.")

me = requests.get(f"{API_URL}/me", headers=HEADERS, timeout=30)
if not me.ok:
    st.error(me.text)
    st.stop()

current_user = me.json().get("user", {})
if current_user.get("role") not in ("owner", "admin"):
    st.error("Admin access required.")
    st.stop()

workspace = requests.get(f"{API_URL}/admin/workspace", headers=HEADERS, timeout=30)
if workspace.ok:
    data = workspace.json()
    st.tabs(["Members", "Organization", "Billing", "Security"])
    cols = st.columns([3, 1])
    with cols[0]:
        st.subheader("Team Members")
        st.caption("Manage who has access to your enterprise workspace.")
    with cols[1]:
        st.button("Invite Member", type="primary", use_container_width=True)

    member_rows = []
    for member in data.get("users", []):
        member_rows.append(
            {
                "user": member.get("email", "workspace user"),
                "role": member.get("role", "viewer"),
                "last_active": member.get("last_active", "Recently"),
                "actions": "Manage",
            }
        )
    if not member_rows:
        member_rows = [
            {"user": "Sarah Chen | sarah.c@analytix.ai", "role": "admin", "last_active": "2 mins ago", "actions": "Manage"},
            {
                "user": "Marcus Thorne | marcus.t@analytix.ai",
                "role": "editor",
                "last_active": "4 hours ago",
                "actions": "Manage",
            },
            {
                "user": "Elena Rodriguez | elena.r@analytix.ai",
                "role": "viewer",
                "last_active": "Yesterday",
                "actions": "Manage",
            },
        ]
    dataframe_table_card(
        member_rows,
        [("user", "User"), ("role", "Role"), ("last_active", "Last Active"), ("actions", "Actions")],
        "No members yet.",
    )

    with st.expander("Invite user"):
        email = st.text_input("Email")
        role = st.selectbox("Role", ["viewer", "analyst", "admin", "owner"])
        if st.button("Send invite") and email:
            response = requests.post(
                f"{API_URL}/admin/users/invite",
                json={"email": email, "role": role},
                headers=HEADERS,
                timeout=30,
            )
            st.success("Invite recorded") if response.ok else st.error(response.text)

    st.subheader("Manage users")
    for member in data.get("users", []):
        cols = st.columns([3, 2, 2, 1])
        cols[0].write(member["email"])
        selected_role = cols[1].selectbox(
            "Role",
            ["owner", "admin", "analyst", "viewer"],
            index=["owner", "admin", "analyst", "viewer"].index(member["role"]),
            key=f"role-{member['id']}",
            label_visibility="collapsed",
        )
        if cols[2].button("Update role", key=f"update-role-{member['id']}"):
            response = requests.patch(
                f"{API_URL}/admin/users/{member['id']}/role",
                json={"role": selected_role},
                headers=HEADERS,
                timeout=30,
            )
            st.success("Role updated") if response.ok else st.error(response.text)
        if cols[3].button("Remove", key=f"remove-user-{member['id']}"):
            response = requests.delete(f"{API_URL}/admin/users/{member['id']}", headers=HEADERS, timeout=30)
            st.success("User removed") if response.ok else st.error(response.text)

    st.subheader("Audit Logs")
    st.dataframe(data.get("audit_logs", []), use_container_width=True)
else:
    st.warning(workspace.text)

health = requests.get(f"{API_URL}/health", timeout=10)
metrics = requests.get(f"{API_URL}/admin/metrics", headers=HEADERS, timeout=30)
if metrics.ok:
    data = metrics.json()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("API Health", health.status_code)
    c2.metric("Queries Today", data.get("total_queries_today", 0))
    c3.metric("Success Rate 7d", f"{data.get('success_rate_7d', 0):.1f}%")
    c4.metric("Avg Latency 7d", data.get("avg_latency_ms_7d", 0))
    st.subheader("Top Questions")
    st.dataframe(data.get("top_5_questions", []), use_container_width=True)
    st.subheader("Models")
    st.dataframe(data.get("top_3_models_used", []), use_container_width=True)
else:
    st.warning(metrics.text)

st.subheader("Query History")
history_status = st.selectbox("Status", ["all", "success", "repaired", "error"])
history = requests.get(f"{API_URL}/history", params={"limit": 200}, headers=HEADERS, timeout=30)
if history.ok:
    rows = history.json().get("items", [])
    if history_status != "all":
        rows = [row for row in rows if row.get("status") == history_status]
    st.dataframe(rows, use_container_width=True)
    if rows:
        import pandas as pd

        csv = pd.DataFrame(rows).to_csv(index=False).encode()
        st.download_button("Export CSV", csv, "query_history.csv", "text/csv")
else:
    st.warning(history.text)

st.subheader("System Health")
system_health = requests.get(f"{API_URL}/admin/system-health", headers=HEADERS, timeout=30)
if system_health.ok:
    for check in system_health.json().get("checks", []):
        st.metric(check["service"], check["status"])
        if check.get("message"):
            st.caption(check["message"])
else:
    st.warning(system_health.text)

floating_assistant()
