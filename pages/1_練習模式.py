import streamlit as st

from components.question_render import ai_button, render_question
from services import bank_service
from services.auth_service import require_login
from services.exam_rules import EXAMS
from services.exam_service import build_practice_paper, is_correct
from utils import ai_handler as ai
from utils import bank_store

st.set_page_config(page_title="練習模式", layout="wide")
require_login()
state = st.session_state
st.title("練習模式")

with st.sidebar:
    cert = st.selectbox("證照", list(EXAMS))
    files = bank_store.list_banks(cert)
    picked_files = st.multiselect("題庫", files, default=files, format_func=lambda p: p.split("/")[-1][:-5])
    bank = bank_service.load(tuple(picked_files)) if picked_files else None
    if bank is None or bank.empty:
        st.warning("請選擇有題目的題庫。")
        st.stop()

    chapters = st.multiselect("章節（不選代表全部）", sorted(bank["Tag"].unique()))
    pool = bank[bank["Tag"].isin(chapters)] if chapters else bank
    count = st.number_input("題數", 1, len(pool), min(20, len(pool)))
    shuffle = st.checkbox("隨機順序", value=True)

    if st.button("開始練習", type="primary"):
        state.practice = {
            "id": state.get("practice", {}).get("id", 0) + 1,
            "paper": build_practice_paper(pool, count, shuffle),
            "answers": {},
            "index": 0,
        }

if "practice" not in state:
    st.info(f"目前共有 {len(pool)} 題，請在左側按「開始練習」。")
    st.stop()

practice = state.practice
paper, answers, index = practice["paper"], practice["answers"], practice["index"]
question = paper[index]
key = f"practice_{practice['id']}_{index}"
correct = sum(is_correct(q, answers.get(q["ID"], "")) for q in paper)

st.progress((index + 1) / len(paper), text=f"第 {index + 1} / {len(paper)} 題｜答對 {correct} 題")
st.caption(question["Tag"])
answered = question["ID"] in answers
answer = render_question(question, key=key, disabled=answered)

if not answered:
    ai_button("💡 AI 提示", ai.hint_prompt(question), key=f"{key}_hint")
    if st.button("提交", type="primary", disabled=not answer):
        answers[question["ID"]] = answer
        st.rerun()
else:
    if is_correct(question, answers[question["ID"]]):
        st.success("答對了！")
    else:
        st.error(f"答錯了，正確答案：{question['Answer']}")
    if question["Explanation"]:
        st.info(f"題庫解析：{question['Explanation']}")
    ai_button("🤖 AI 詳解", ai.explain_prompt(question), key=f"{key}_explain")

previous_col, next_col = st.columns(2)
if previous_col.button("上一題", disabled=index == 0):
    practice["index"] -= 1
    st.rerun()
if next_col.button("下一題", disabled=index == len(paper) - 1):
    practice["index"] += 1
    st.rerun()
