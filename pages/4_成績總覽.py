import streamlit as st

from services.auth_service import require_login
from utils import db_handler as db

st.set_page_config(page_title="成績總覽", layout="wide")
require_login(admin=True)
st.title("成績總覽")

records = db.get_all_records()
if records.empty:
    st.info("尚無考試紀錄。")
    st.stop()

st.dataframe(records, hide_index=True)
st.download_button("下載 CSV", records.to_csv(index=False).encode("utf-8-sig"), "exam_records.csv", "text/csv")
