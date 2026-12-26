import json
from contextlib import contextmanager

import bcrypt
import mysql.connector
import pandas as pd

from utils.config import get_setting

SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS users (
        username VARCHAR(50) PRIMARY KEY,
        name VARCHAR(50) NOT NULL,
        password_hash VARCHAR(100) NOT NULL,
        department VARCHAR(50) NOT NULL DEFAULT '',
        role VARCHAR(10) NOT NULL DEFAULT 'USER'
    ) DEFAULT CHARSET = utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS records (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) NOT NULL,
        cert VARCHAR(50) NOT NULL,
        total_score INT NOT NULL,
        passed BOOLEAN NOT NULL,
        fail_reason VARCHAR(50) NOT NULL DEFAULT '',
        section_scores JSON NOT NULL,
        wrong_questions JSON NOT NULL,
        duration_seconds INT NOT NULL,
        exam_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (username) REFERENCES users (username)
    ) DEFAULT CHARSET = utf8mb4
    """,
]


@contextmanager
def _cursor():
    connection = mysql.connector.connect(
        host=get_setting("DB_HOST", "127.0.0.1"),
        port=int(get_setting("DB_PORT", 3308)),
        database=get_setting("DB_NAME", "ai_exam"),
        user=get_setting("DB_USER", "root"),
        password=get_setting("DB_PASSWORD", ""),
        connection_timeout=5,
    )
    try:
        cursor = connection.cursor(dictionary=True)
        yield cursor
        connection.commit()
    finally:
        connection.close()  # 未 commit 的變更會自動復原


def init_db() -> None:
    with _cursor() as cursor:
        for statement in SCHEMA:
            cursor.execute(statement)


def create_user(username: str, name: str, password: str, department: str = "", role: str = "USER") -> None:
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with _cursor() as cursor:
        cursor.execute(
            "INSERT INTO users (username, name, password_hash, department, role) VALUES (%s, %s, %s, %s, %s)",
            (username, name, password_hash, department, role),
        )


def login_user(username: str, password: str) -> dict | None:
    with _cursor() as cursor:
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
    if user is None or not bcrypt.checkpw(password.encode(), user.pop("password_hash").encode()):
        return None
    return user


def save_record(username: str, cert: str, result: dict, wrong_questions: list[dict], duration: int) -> None:
    with _cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO records
                (username, cert, total_score, passed, fail_reason, section_scores, wrong_questions, duration_seconds)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                username,
                cert,
                result["total_score"],
                result["passed"],
                result["fail_reason"],
                json.dumps(result["section_scores"], ensure_ascii=False),
                json.dumps(wrong_questions, ensure_ascii=False),
                duration,
            ),
        )


def get_user_records(username: str) -> list[dict]:
    with _cursor() as cursor:
        cursor.execute("SELECT * FROM records WHERE username = %s ORDER BY exam_date DESC, id DESC", (username,))
        records = cursor.fetchall()
    for record in records:
        record["section_scores"] = json.loads(record["section_scores"])
        record["wrong_questions"] = json.loads(record["wrong_questions"])
    return records


def get_all_records() -> pd.DataFrame:
    with _cursor() as cursor:
        cursor.execute(
            """
            SELECT u.name AS 姓名, u.department AS 部門, r.cert AS 證照, r.total_score AS 總分,
                   IF(r.passed, '合格', '不合格') AS 結果, r.exam_date AS 考試時間
            FROM records r JOIN users u ON r.username = u.username
            ORDER BY r.exam_date DESC, r.id DESC
            """
        )
        return pd.DataFrame(cursor.fetchall())
