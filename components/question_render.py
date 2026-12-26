import streamlit as st

from utils import ai_handler as ai


def render_question(question: dict, key: str, disabled: bool = False) -> str:
    """顯示題目並回傳作答，例如 "A"、"BC"；未作答時為空字串。"""
    st.markdown(question["Question"])
    if question["Image"]:
        try:
            st.image(question["Image"])
        except Exception:
            st.caption("圖片無法載入")

    options = [f"{label}. {text}" for label, text in question["Choices"]]
    if question["Type"] == "MC":
        picked = st.multiselect("（複選）選擇所有正確選項", options, key=key, disabled=disabled)
    else:
        # 預設不選，避免未作答被當成選了第一個選項
        choice = st.radio("（單選）選擇一個答案", options, index=None, key=key, disabled=disabled)
        picked = [choice] if choice else []
    return "".join(sorted(option[0] for option in picked))


def ai_button(label: str, prompt: str, key: str) -> None:
    """按下後呼叫 AI 並顯示結果；沒有設定金鑰時不顯示。"""
    if not ai.ai_ready():
        return
    if st.button(label, key=key):
        try:
            with st.spinner("AI 分析中…"):
                st.session_state[f"{key}_result"] = ai.generate(prompt)
        except Exception as e:
            st.error(f"AI 暫時無法使用：{e}")
    if f"{key}_result" in st.session_state:
        st.info(st.session_state[f"{key}_result"])


def render_wrong_questions(questions: list[dict], key: str) -> None:
    if not questions:
        st.success("沒有錯題！")
        return
    for i, question in enumerate(questions, start=1):
        with st.expander(f"{i}. {question['Question']}", expanded=(i == 1)):
            for label, text in question["Choices"]:
                mark = "✅" if label in question["Answer"] else "❌" if label in question["YourAnswer"] else "　"
                st.write(f"{mark} {label}. {text}")
            st.write(f"你的作答：{question['YourAnswer'] or '未作答'}｜正確答案：{question['Answer']}")
            if question["Explanation"]:
                st.caption(f"題庫解析：{question['Explanation']}")
            ai_button("🤖 AI 詳解", ai.explain_prompt(question), key=f"{key}_{i}")
