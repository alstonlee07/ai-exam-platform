"""以假的資料庫操作畫面，不需要 MySQL 或 AI 金鑰。"""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from utils import ai_handler
from utils import db_handler as db

ROOT = Path(__file__).resolve().parent.parent
USER = {"username": "amy", "name": "王小美", "department": "", "role": "USER"}


@pytest.fixture(autouse=True)
def saved(monkeypatch):
    records = []
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "login_user", lambda username, password: USER if password == "ok" else None)
    monkeypatch.setattr(db, "save_record", lambda *args: records.append(args))
    monkeypatch.setattr(db, "get_all_records", pd.DataFrame)
    return records


def open_page(path, user=USER):
    page = AppTest.from_file(str(ROOT / path), default_timeout=30)
    if user:
        page.session_state["user"] = user
    page.run()
    assert not page.exception
    return page


def click(page, label):
    next(b for b in page.button if b.label == label).click().run()
    assert not page.exception


def answer_all(page, correct=True):
    for question, i in zip(page.session_state["mock"]["paper"], range(len(page.session_state["mock"]["paper"]))):
        right = [f"{label}. {text}" for label, text in question["Choices"] if label in question["Answer"]]
        wrong = [f"{label}. {text}" for label, text in question["Choices"] if label not in question["Answer"]]
        mock = page.session_state["mock"]
        key = f"mock_{mock['id']}_{len(mock['results'])}_{i + 1}"
        if question["Type"] == "MC":
            page.multiselect(key=key).set_value(right if correct else wrong)
        else:
            page.radio(key=key).set_value((right if correct else wrong)[0])
    page.run()


def test_login():
    page = open_page("app.py", user=None)
    page.text_input[0].input("amy")
    page.text_input[1].input("bad")
    click(page, "登入")
    assert page.error
    page.text_input[1].input("ok")
    click(page, "登入")
    assert "user" in page.session_state


@pytest.mark.parametrize("path", ["pages/4_成績總覽.py", "pages/5_題庫分類.py"])
def test_admin_pages_reject_normal_users(path):
    assert "僅限管理員" in open_page(path).error[0].value
    assert not open_page(path, {**USER, "role": "ADMIN"}).error


def test_mock_exam_runs_all_sections_and_saves_once(saved):
    page = open_page("pages/2_模擬考.py")
    click(page, "開始模擬考")
    answer_all(page)
    click(page, "交卷")
    click(page, "開始下一科：保險實務")
    answer_all(page, correct=False)
    click(page, "交卷")
    page.run()

    assert len(saved) == 1
    username, cert, result, wrong, _ = saved[0]
    assert (username, cert, result["section_scores"]) == ("amy", "人身", {"保險法規": 100, "保險實務": 0})
    assert result["fail_reason"] == "總分不足"
    assert len(wrong) == 8


def test_unanswered_questions_are_wrong(saved):
    page = open_page("pages/2_模擬考.py")
    page.selectbox[0].select("外幣").run()
    click(page, "開始模擬考")
    click(page, "交卷")
    assert saved[0][2]["total_score"] == 0


def test_mock_exam_is_submitted_when_time_runs_out(saved):
    page = open_page("pages/2_模擬考.py")
    page.selectbox[0].select("外幣").run()
    click(page, "開始模擬考")
    answer_all(page)
    page.session_state["mock"]["started_at"] -= 60 * 60
    page.run()
    assert saved[0][2]["total_score"] == 100


def test_practice_locks_answer_and_shows_ai_only_with_key(monkeypatch):
    page = open_page("pages/1_練習模式.py")
    click(page, "開始練習")
    assert not any("AI" in b.label for b in page.button)

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(ai_handler, "generate", lambda prompt: "想想誰會拿到錢")
    page.run()
    click(page, "💡 AI 提示")
    assert any("想想誰會拿到錢" in i.value for i in page.info)

    page.radio[0].set_value(page.radio[0].options[0]).run()
    click(page, "提交")
    assert page.radio[0].disabled
    assert page.success or page.error


def test_ai_failure_does_not_break_the_page(monkeypatch):
    def broken(prompt):
        raise RuntimeError("API 忙碌")

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(ai_handler, "generate", broken)
    page = open_page("pages/1_練習模式.py")
    click(page, "開始練習")
    click(page, "💡 AI 提示")
    assert "API 忙碌" in page.error[0].value
