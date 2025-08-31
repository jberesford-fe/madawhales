import hmac
import os

import streamlit as st


def get_auth_pair() -> tuple[str | None, str | None]:
    # 1) Local `.streamlit/secrets.toml`
    try:
        auth = st.secrets["auth"]
        return str(auth.get("username")), str(auth.get("password"))
    except Exception:
        pass
    # 2) Hugging Face env vars
    user = os.getenv("username")
    pwd = os.getenv("password")
    return user, pwd


def check_credentials(input_user: str, input_pwd: str) -> bool:
    user, pwd = get_auth_pair()
    if not user or not pwd:
        return False
    return hmac.compare_digest(input_user or "", user) and hmac.compare_digest(
        input_pwd or "", pwd
    )
