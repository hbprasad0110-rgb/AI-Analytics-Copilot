import pandas as pd
import requests
import streamlit as st

from auth_helpers import get_api_url, get_auth_headers
from auth_helpers import require_login
from ui_helpers import apply_theme, page_header, sidebar_status


st.set_page_config(page_title="Upload Analytics | AI Analytics Copilot", layout="wide")
API_URL = get_api_url()
HEADERS = get_auth_headers()

apply_theme()
require_login()
sidebar_status()
page_header("Upload Analytics", "Analyze CSV and Excel files with temporary schema discovery and natural-language questions.")

uploaded = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"])
if uploaded and st.button("Create upload session"):
    files = {"file": (uploaded.name, uploaded.getvalue())}
    response = requests.post(f"{API_URL}/upload", files=files, headers=HEADERS, timeout=120)
    if response.ok:
        st.session_state["upload_session"] = response.json()
        st.success("Upload session ready")
    else:
        st.error(response.text)

session = st.session_state.get("upload_session")
if session:
    st.code(session["schema_text"])
    question = st.text_input("Ask about this file")
    if st.button("Ask upload") and question:
        response = requests.post(
            f"{API_URL}/upload/{session['session_id']}/ask",
            json={"question": question},
            headers=HEADERS,
            timeout=180,
        )
        if response.ok:
            answer = response.json()
            st.code(answer["sql"], language="sql")
            st.dataframe(pd.DataFrame(answer.get("data", [])), use_container_width=True)
        else:
            st.error(response.text)
