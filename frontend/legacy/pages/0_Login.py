import requests
import streamlit as st

from auth_helpers import DEMO_ACCESS_TOKEN, get_api_url, get_demo_credentials, logout
from ui_helpers import apply_theme, page_header

try:
    from supabase import create_client
except Exception:  # pragma: no cover - optional until frontend deps are installed
    create_client = None


st.set_page_config(page_title="Login | AI Analytics Copilot", layout="centered")
apply_theme()
page_header("Sign in", "Use Supabase for production or the temporary demo credential for local validation.")

supabase_url = st.secrets.get("SUPABASE_URL", "")
anon_key = st.secrets.get("SUPABASE_ANON_KEY", "")
demo = get_demo_credentials()

if st.session_state.get("access_token"):
    st.success(f"Signed in as {st.session_state.get('user_email', 'workspace user')}")
    if st.button("Logout"):
        logout()
        st.rerun()
    st.stop()

tab_demo, tab_supabase = st.tabs(["Temporary credential", "Supabase"])

with tab_demo:
    st.info("Temporary credential for local validation. Replace this with Supabase users before production traffic.")
    st.code(f"Email: {demo['email']}\nPassword: {demo['password']}", language="text")
    email = st.text_input("Demo email", value=demo["email"])
    password = st.text_input("Demo password", value=demo["password"], type="password")
    if st.button("Continue with demo", type="primary"):
        if email == demo["email"] and password == demo["password"]:
            st.session_state["access_token"] = DEMO_ACCESS_TOKEN
            st.session_state["demo_authenticated"] = True
            st.session_state["user_email"] = email
            st.success("Demo session ready")
            st.rerun()
        else:
            st.error("The temporary credential did not match.")

with tab_supabase:
    if not supabase_url or not anon_key:
        st.warning("Supabase is not configured in Streamlit secrets.")
        st.caption(f"API: {get_api_url()}")
    else:
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        if st.button("Sign in with Supabase", type="primary") and email and password:
            if create_client:
                client = create_client(supabase_url, anon_key)
                response = client.auth.sign_in_with_password({"email": email, "password": password})
                st.session_state["access_token"] = response.session.access_token
                st.session_state["user_email"] = email
                st.success("Signed in")
                st.rerun()
            else:
                url = f"{supabase_url.rstrip('/')}/auth/v1/token?grant_type=password"
                headers = {"apikey": anon_key, "Content-Type": "application/json"}
                response = requests.post(url, headers=headers, json={"email": email, "password": password}, timeout=30)
                if response.ok:
                    st.session_state["access_token"] = response.json()["access_token"]
                    st.session_state["user_email"] = email
                    st.success("Signed in")
                    st.rerun()
                else:
                    st.error(response.text)
