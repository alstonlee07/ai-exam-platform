import streamlit as st

from components.auth_ui import render_login_form, render_user_panel
from utils import db_handler as db


@st.cache_resource(show_spinner=False)
def _init_db_once() -> None:
    db.init_db()


def require_login(admin: bool = False) -> dict:
    """未登入時顯示登入畫面並停止頁面；已登入則回傳使用者。"""
    try:
        _init_db_once()
    except Exception as e:
        st.error(f"無法連接資料庫，請確認 MySQL 已啟動且設定正確：{e}")
        st.stop()

    user = st.session_state.get("user")
    if user is None:
        submitted = render_login_form()
        if submitted:
            user = db.login_user(*submitted)
            if user:
                st.session_state.user = user
                st.rerun()
            st.error("帳號或密碼錯誤")
        st.stop()

    with st.sidebar:
        render_user_panel(user)
    if admin and user["role"] != "ADMIN":
        st.error("此頁面僅限管理員使用。")
        st.stop()
    return user
