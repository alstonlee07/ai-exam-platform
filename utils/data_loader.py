"""將不同欄位格式的 Excel 題庫轉成統一格式。"""

from io import BytesIO

import pandas as pd

# 統一欄位 -> 各來源可能使用的欄位名稱
COLUMN_ALIASES = {
    "ID": ["編號", "題目編號", "題號"],
    "Question": ["題目", "題幹", "題目內容", "問題"],
    "Answer": ["正確選項", "答案", "標準答案", "CorrectAnswer"],
    "Explanation": ["解答說明", "解析", "詳解"],
    "Image": ["圖片", "圖檔"],
    "Tag": ["AI分類章節", "章節", "分類", "科目"],
}
OPTION_ALIASES = {
    label: [f"選項{number}", f"選項{chinese}", f"答案選項{number}", f"Option{label}", label]
    for label, number, chinese in zip("ABCDE", "12345", "一二三四五")
}
ANSWER_LABELS = dict(zip("12345一二三四五", "ABCDEABCDE"))
SKIPPED_SHEETS = ("修改紀錄", "空白", "附錄")


def _text(value) -> str:
    return "" if pd.isna(value) else str(value).strip()


def normalize_answer(value) -> str:
    """將 1、2.0、(3)、一、A,B 等寫法統一為 A~E 的組合，例如 AB。"""
    text = _text(value).upper()
    if text.endswith(".0"):
        text = text[:-2]
    labels = {ANSWER_LABELS.get(char, char) for char in text}
    return "".join(sorted(labels & set("ABCDE")))


def _pack_choices(row) -> tuple[list[tuple[str, str]], str]:
    """整理選項；選項開頭的星號代表正確答案。"""
    choices, starred = [], ""
    for label, columns in OPTION_ALIASES.items():
        text = next((_text(row[c]) for c in columns if c in row and _text(row[c])), "")
        if not text:
            continue
        if text[0] in "*＊":
            starred += label
        choices.append((label, text.lstrip("*＊").strip()))
    return choices, starred


def normalize_bank(df: pd.DataFrame, sheet_name: str = "") -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).replace("\n", "").replace(" ", "").strip() for c in df.columns]

    for target, aliases in COLUMN_ALIASES.items():
        if target not in df.columns:
            source = next((c for c in aliases if c in df.columns), None)
            df[target] = df[source] if source else ""
        df[target] = df[target].map(_text)

    packed = [_pack_choices(row) for _, row in df.iterrows()]
    df["Choices"] = [choices for choices, _ in packed]
    df["Answer"] = [
        normalize_answer(answer) or starred for answer, (_, starred) in zip(df["Answer"], packed)
    ]
    df["Type"] = df["Answer"].map(lambda a: "MC" if len(a) > 1 else "SC")
    df.loc[df["Tag"] == "", "Tag"] = sheet_name

    # 沒有題目、答案或選項不足的列無法出題
    usable = (df["Question"] != "") & (df["Answer"] != "") & (df["Choices"].map(len) >= 2)
    columns = ["ID", "Question", "Choices", "Answer", "Type", "Explanation", "Image", "Tag"]
    return df.loc[usable, columns].reset_index(drop=True)


def load_banks(contents: list[bytes]) -> pd.DataFrame:
    """合併一或多個題庫檔案的所有工作表。"""
    frames = []
    for content in contents:
        sheets = pd.read_excel(BytesIO(content), sheet_name=None)
        for name, sheet in sheets.items():
            if not any(word in name for word in SKIPPED_SHEETS):
                frames.append(normalize_bank(sheet, name))

    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()

    bank = pd.concat(frames, ignore_index=True)
    # 作答以 ID 記錄；缺少或跨工作表重複時重新編號，避免答案互相覆蓋
    if (bank["ID"] == "").any() or bank["ID"].duplicated().any():
        bank["ID"] = [f"Q{i}" for i in range(1, len(bank) + 1)]
    return bank
