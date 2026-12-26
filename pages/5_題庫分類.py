import pandas as pd
import streamlit as st

from services.auth_service import require_login
from services.exam_rules import EXAMS
from services.sorting_service import CHAPTER, QUESTION, SOURCE, UNSURE, chapters_of, classify, merge_into_banks
from utils import ai_handler as ai

st.set_page_config(page_title="題庫分類", layout="wide")
require_login(admin=True)
state = st.session_state
st.title("題庫自動分類")
st.write("先用關鍵字分類，分不出來的題目再交給 AI。確認結果後才會併入題庫。")
if not ai.ai_ready():
    st.caption("尚未設定 GEMINI_API_KEY，只會使用關鍵字分類。")

cert = st.selectbox("證照", list(EXAMS))
uploaded = st.file_uploader("上傳 Excel 題庫", type=["xlsx"])

if uploaded and st.button("開始分類", type="primary"):
    progress = st.progress(0.0, text="分類中…")

    def generate(prompt: str) -> str:
        return ai.generate(prompt, temperature=0.1, json_output=True)

    try:
        sheets = pd.read_excel(uploaded, sheet_name=None)
        state.classified = {
            "cert": cert,
            "data": classify(cert, sheets, generate if ai.ai_ready() else None, progress.progress),
        }
    except ValueError as e:
        st.error(f"無法處理檔案：{e}")
    progress.empty()

if "classified" in state:
    classified = state.classified
    data = classified["data"]
    st.subheader(f"分類結果：{classified['cert']}")
    for column, (source, count) in zip(st.columns(3), data[SOURCE].value_counts().items()):
        column.metric(source, f"{count} 題")
    if (data[SOURCE] == UNSURE).any():
        st.warning("「待確認」的題目暫時放在預設章節，請在表格中修正。")

    edited = st.data_editor(
        data[[QUESTION, CHAPTER, SOURCE]],
        column_config={CHAPTER: st.column_config.SelectboxColumn(options=chapters_of(classified["cert"]), required=True)},
        disabled=[QUESTION, SOURCE],
        hide_index=True,
    )
    if st.button("確認並併入題庫"):
        counts = merge_into_banks(classified["cert"], data.assign(**{CHAPTER: edited[CHAPTER]}))
        del state.classified
        for path, total in counts.items():
            st.success(f"{path} 已更新，共 {total} 題")
