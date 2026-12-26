import streamlit as st

from services.auth_service import require_login

st.set_page_config(page_title="保險證照 AI 考照平台", layout="wide")
user = require_login()

st.title("保險證照 AI 考照平台")
st.write(f"{user['name']}，歡迎回來。請從左側選單開始：")
st.markdown(
    "- **練習模式**：選擇章節，逐題作答並查看解析\n"
    "- **模擬考**：依各科題數、時間與及格標準進行\n"
    "- **歷史成績**：回顧成績與錯題"
)
if user["role"] == "ADMIN":
    st.markdown("- **成績總覽**、**題庫分類**：管理員功能")
