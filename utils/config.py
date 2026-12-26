import os

import streamlit as st


def get_setting(key: str, default=None):
    """讀取設定：環境變數優先，其次為 .streamlit/secrets.toml。"""
    if os.getenv(key):
        return os.environ[key]
    try:
        return st.secrets.get(key) or default
    except FileNotFoundError:  # 沒有 secrets.toml
        return default
