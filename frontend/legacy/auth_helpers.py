import streamlit as st


DEMO_ACCESS_TOKEN = "local-dev-token"


def get_api_url():
    return st.secrets.get("API_URL", "http://localhost:8000")


def get_demo_credentials():
    return {
        "email": st.secrets.get("DEMO_EMAIL", "demo@copilot.local"),
        "password": st.secrets.get("DEMO_PASSWORD", "demo-pass"),
    }


def is_authenticated():
    return bool(st.session_state.get("access_token") or st.session_state.get("demo_authenticated"))


def get_auth_headers():
    token = st.session_state.get("access_token")
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def logout():
    for key in ("access_token", "demo_authenticated", "user_email"):
        st.session_state.pop(key, None)


def require_login():
    if is_authenticated():
        return
    st.warning("Please sign in from the Login page to continue.")
    st.page_link("pages/0_Login.py", label="Open Login")
    st.stop()
