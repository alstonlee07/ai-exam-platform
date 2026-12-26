import pytest
import streamlit as st

from utils import config


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    """測試不讀取個人的 secrets.toml，也不沿用前一個測試的快取。"""
    monkeypatch.setattr(config.st, "secrets", {})
    for key in ("GEMINI_API_KEY", "BANK_STORAGE"):
        monkeypatch.delenv(key, raising=False)
    st.cache_data.clear()
    st.cache_resource.clear()
