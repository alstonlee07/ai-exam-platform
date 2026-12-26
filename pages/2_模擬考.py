import time

import streamlit as st

from components.question_render import ai_button, render_question, render_wrong_questions
from services import bank_service
from services.auth_service import require_login
from services.exam_rules import EXAMS
from services.exam_service import build_mock_paper, grade, judge
from utils import ai_handler as ai
from utils import db_handler as db

st.set_page_config(page_title="模擬考", layout="wide")
user = require_login()
state = st.session_state
st.title("模擬考")


def start_section(mock: dict, section: dict) -> None:
    bank = bank_service.load((section["bank"],))
    if bank.empty:
        st.error(f"找不到「{section['name']}」的題庫。")
        st.stop()
    mock.update(paper=build_mock_paper(bank, section), started_at=time.time())


def submit_section(mock: dict, section: dict) -> None:
    elapsed = min(time.time() - mock["started_at"], section["minutes"] * 60)
    mock["duration"] += int(elapsed)
    mock["results"][section["name"]] = grade(mock.pop("paper"), mock.pop("answers", {}))


def show_result(mock: dict, exam: dict) -> None:
    results = mock["results"]
    wrong = [question for result in results.values() for question in result["wrong"]]
    outcome = judge(exam, {name: result["score"] for name, result in results.items()})
    if not mock.get("saved"):
        db.save_record(user["username"], mock["cert"], outcome, wrong, mock["duration"])
        mock["saved"] = True

    if outcome["passed"]:
        st.success(f"總分 {outcome['total_score']}，合格")
    else:
        st.error(f"總分 {outcome['total_score']}，不合格（{outcome['fail_reason']}）")
    for column, (name, result) in zip(st.columns(len(results)), results.items()):
        column.metric(name, f"{result['score']} 分")
        column.caption(f"答對 {result['correct']} / {result['total']} 題")

    if wrong:
        ai_button("🤖 AI 弱點分析", ai.weakness_prompt(wrong), key=f"mock_{mock['id']}_weakness")
    st.subheader("錯題檢討")
    render_wrong_questions(wrong, key=f"mock_{mock['id']}_wrong")


@st.fragment(run_every=1)
def show_timer(deadline: float) -> None:
    remaining = max(0, int(deadline - time.time()))
    st.metric("剩餘時間", f"{remaining // 60:02d}:{remaining % 60:02d}")
    if remaining == 0:
        st.rerun()  # 重新執行整頁，由下方判斷逾時並自動交卷


mock = state.get("mock")
if mock is None:
    cert = st.selectbox("證照", list(EXAMS))
    exam = EXAMS[cert]
    for section in exam["sections"]:
        st.write(f"- {section['name']}：{section['questions']} 題，{section['minutes']} 分鐘")
    rule = f"總分 {exam['pass_total']} 分"
    if "pass_each" in exam:
        rule += f"，且每科至少 {exam['pass_each']} 分"
    st.write(f"及格標準：{rule}")
    st.caption("題庫題數不足時，會使用全部題目，並換算為 100 分。")
    if st.button("開始模擬考", type="primary"):
        state.mock_count = state.get("mock_count", 0) + 1
        state.mock = {"id": state.mock_count, "cert": cert, "results": {}, "duration": 0}
        start_section(state.mock, exam["sections"][0])
        st.rerun()
    st.stop()

exam = EXAMS[mock["cert"]]
if st.sidebar.button("結束並重新開始"):
    del state.mock
    st.rerun()

if len(mock["results"]) == len(exam["sections"]):
    show_result(mock, exam)
    st.stop()

number = len(mock["results"])
section = exam["sections"][number]
if "paper" not in mock:
    st.success(f"已完成「{exam['sections'][number - 1]['name']}」。")
    if st.button(f"開始下一科：{section['name']}", type="primary"):
        start_section(mock, section)
        st.rerun()
    st.stop()

deadline = mock["started_at"] + section["minutes"] * 60
if time.time() >= deadline:
    submit_section(mock, section)
    st.rerun()

with st.sidebar:
    show_timer(deadline)
st.subheader(f"第 {number + 1} 科：{section['name']}")
answers = mock["answers"] = {}
for i, question in enumerate(mock["paper"], start=1):
    st.markdown(f"**第 {i} 題**")
    answers[question["ID"]] = render_question(question, key=f"mock_{mock['id']}_{number}_{i}")
    st.divider()

unanswered = sum(not answer for answer in answers.values())
if unanswered:
    st.caption(f"還有 {unanswered} 題未作答，未作答視為答錯。")
if st.button("交卷", type="primary"):
    submit_section(mock, section)
    st.rerun()
