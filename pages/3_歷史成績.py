import pandas as pd
import streamlit as st

from components.question_render import render_wrong_questions
from services.auth_service import require_login
from utils import db_handler as db

st.set_page_config(page_title="歷史成績", layout="wide")
user = require_login()
st.title("歷史成績")

records = db.get_user_records(user["username"])
if not records:
    st.info("尚無模擬考紀錄。")
    st.stop()

st.dataframe(
    pd.DataFrame(
        {
            "考試時間": r["exam_date"],
            "證照": r["cert"],
            "總分": r["total_score"],
            "結果": "合格" if r["passed"] else f"不合格（{r['fail_reason']}）",
            "各科成績": "｜".join(f"{name} {score}" for name, score in r["section_scores"].items()),
            "作答時間（分）": round(r["duration_seconds"] / 60, 1),
        }
        for r in records
    ),
    hide_index=True,
)

record = st.selectbox(
    "查看錯題", records, format_func=lambda r: f"{r['exam_date']:%Y-%m-%d %H:%M} {r['cert']}（{r['total_score']} 分）"
)
render_wrong_questions(record["wrong_questions"], key=f"history_{record['id']}")
