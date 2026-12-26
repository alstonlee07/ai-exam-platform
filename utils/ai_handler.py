import streamlit as st
from google import genai
from google.genai import types

from utils.config import get_setting


def ai_ready() -> bool:
    return bool(get_setting("GEMINI_API_KEY"))


@st.cache_data(ttl=3600, show_spinner=False)
def generate(prompt: str, temperature: float = 0.3, json_output: bool = False) -> str:
    """呼叫 Gemini；相同提示會使用快取。失敗時拋出例外，避免把錯誤訊息存進快取。"""
    client = genai.Client(api_key=get_setting("GEMINI_API_KEY"))
    response = client.models.generate_content(
        model=get_setting("GEMINI_MODEL", "gemini-2.5-flash"),
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=temperature,
            response_mime_type="application/json" if json_output else None,
        ),
    )
    if not response.text:
        raise RuntimeError("AI 沒有回傳內容")
    return response.text.strip()


def _describe(question: dict) -> str:
    choices = "\n".join(f"{label}. {text}" for label, text in question["Choices"])
    return f"題目：{question['Question']}\n選項：\n{choices}\n題庫解析：{question['Explanation'] or '（無）'}"


def hint_prompt(question: dict) -> str:
    return (
        "你是考試助教。請用 1～2 句提示思考方向，不可說出答案代號，也不可直接寫出正確選項的內容。"
        "以題庫解析為準，不足時再補充概念。\n\n" + _describe(question)
    )


def explain_prompt(question: dict) -> str:
    return (
        "你是解題老師。請以題庫解析為準，精簡說明正確選項為何正確，其他選項為何錯誤。\n\n"
        f"{_describe(question)}\n正確答案：{'、'.join(question['Answer'])}"
    )


def weakness_prompt(wrong_questions: list[dict]) -> str:
    items = "\n".join(f"- [{q['Tag'] or '未分類'}] {q['Question']}" for q in wrong_questions)
    return (
        "你是保險證照考試教練。以下是學生這次考試的全部錯題，請用 Markdown 直接輸出：\n"
        "1. 弱點分布：哪些章節錯最多\n2. 可能混淆的觀念\n3. 三點具體的複習建議\n\n" + items
    )
