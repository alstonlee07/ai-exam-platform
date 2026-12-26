"""需要 MySQL：設定 TEST_DB_NAME 等環境變數後才會執行。資料表會被清空，請勿指向正式資料庫。"""

import os

import pytest

from utils import db_handler as db

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DB_NAME"), reason="未設定 TEST_DB_NAME")

RESULT = {"total_score": 140, "section_scores": {"保險法規": 80, "保險實務": 60}, "passed": True, "fail_reason": ""}
WRONG = [{"Question": "題目", "Choices": [["A", "甲"]], "Answer": "A", "YourAnswer": ""}]


@pytest.fixture(autouse=True)
def database(monkeypatch):
    monkeypatch.setenv("DB_NAME", os.environ["TEST_DB_NAME"])
    db.init_db()
    with db._cursor() as cursor:
        cursor.execute("DELETE FROM records")
        cursor.execute("DELETE FROM users")
    db.create_user("amy", "王小美", "correct-password", "業務部")


def test_login():
    user = db.login_user("amy", "correct-password")
    assert (user["name"], user["role"]) == ("王小美", "USER")
    assert "password_hash" not in user
    assert db.login_user("amy", "wrong") is None
    assert db.login_user("nobody", "correct-password") is None


def test_password_is_not_stored_as_plain_text():
    with db._cursor() as cursor:
        cursor.execute("SELECT password_hash FROM users")
        assert "correct-password" not in cursor.fetchone()["password_hash"]


def test_records_are_saved_per_user():
    db.create_user("bob", "陳大明", "correct-password")
    db.save_record("amy", "人身", RESULT, WRONG, 90)
    (record,) = db.get_user_records("amy")
    assert record["section_scores"] == RESULT["section_scores"]
    assert record["wrong_questions"] == WRONG
    assert db.get_user_records("bob") == []
    assert db.get_all_records()["結果"].tolist() == ["合格"]
