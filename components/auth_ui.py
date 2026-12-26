import streamlit as st


def render_login_form() -> tuple[str, str] | None:
    st.title("保險證照 AI 考照平台")
    with st.form("login"):
        username = st.text_input("帳號")
        password = st.text_input("密碼", type="password")
        if st.form_submit_button("登入", type="primary"):
            return username.strip(), password
    return None


def render_user_panel(user: dict) -> None:
    st.write(f"👤 **{user['name']}** {user['department']}")
    if st.button("登出"):
        st.session_state.clear()
        st.rerun()
