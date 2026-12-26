"""題庫自動分類：先比對關鍵字，分不出來的題目再交給 AI。"""

import difflib
import json
import time
from collections import Counter
from io import BytesIO
from pathlib import Path
from typing import Callable

import pandas as pd

from services.exam_rules import EXAMS
from utils import bank_store

KEYWORDS_FILE = Path(__file__).resolve().parent.parent / "keywords.json"
QUESTION, CHAPTER, SOURCE = "題目", "AI分類章節", "分類來源"
OPTIONS = [f"選項{n}" for n in "一二三四"] + [f"選項{n}" for n in "1234"]
BY_KEYWORD, BY_AI, UNSURE = "關鍵字", "AI判斷", "待確認"
BATCH_SIZE = 10
MIN_SCORE = 2


def chapters_of(cert: str) -> list[str]:
    return [chapter for section in EXAMS[cert]["sections"] for chapter in section["chapters"]]


def load_keywords(cert: str) -> dict[str, list[str]]:
    keywords = json.loads(KEYWORDS_FILE.read_text(encoding="utf-8")).get(cert, {})
    return {chapter: keywords.get(chapter, []) for chapter in chapters_of(cert)}


def match_keywords(text: str, keywords: dict[str, list[str]]) -> str | None:
    """章節名稱出現得 5 分，每個關鍵字得 1 分；分數不足或同分時不判斷。"""
    scores = Counter()
    for chapter, words in keywords.items():
        scores[chapter] = 5 * (chapter in text) + sum(word in text for word in words)
    (best, score), (_, second) = scores.most_common(2)
    return best if score >= MIN_SCORE and score > second else None


def ask_ai(questions: dict[str, str], chapters: list[str], generate: Callable[[str], str], retries: int = 3) -> dict:
    """請 AI 批次分類，回傳 {題目編號: 章節}；無法辨識的章節不會列入。"""
    listed = "\n\n".join(f"ID {key}:\n{text}" for key, text in questions.items())
    prompt = (
        f"請將下列題目分類到最合適的章節。可選章節：\n{chapters}\n\n{listed}\n\n"
        '請回傳 JSON：[{"id": "題目編號", "chapter": "章節名稱"}]'
    )
    for attempt in range(retries):
        try:
            answers = json.loads(generate(prompt))
            break
        except Exception:
            if attempt == retries - 1:
                return {}
            time.sleep(5 * (attempt + 1))

    result = {}
    for answer in answers:
        close = difflib.get_close_matches(str(answer.get("chapter", "")), chapters, n=1, cutoff=0.6)
        if close and str(answer.get("id")) in questions:
            result[str(answer["id"])] = close[0]
    return result


def classify(
    cert: str,
    sheets: dict[str, pd.DataFrame],
    generate: Callable[[str], str] | None = None,
    on_progress: Callable[[float], None] = lambda ratio: None,
) -> pd.DataFrame:
    """分類所有題目。generate 為 None 時只使用關鍵字。"""
    frames = [df for df in sheets.values() if QUESTION in df.columns]
    if not frames:
        raise ValueError(f"找不到「{QUESTION}」欄位")
    df = pd.concat(frames, ignore_index=True)
    df = df[df[QUESTION].fillna("").astype(str).str.strip() != ""].reset_index(drop=True)

    options = [c for c in OPTIONS if c in df.columns]
    texts = df[[QUESTION, *options]].fillna("").astype(str).agg(" ".join, axis=1)
    keywords = load_keywords(cert)
    chapters = [match_keywords(text, keywords) for text in texts]
    sources = [BY_KEYWORD if chapter else UNSURE for chapter in chapters]

    unsure = [i for i, chapter in enumerate(chapters) if chapter is None]
    if generate:
        for start in range(0, len(unsure), BATCH_SIZE):
            batch = unsure[start : start + BATCH_SIZE]
            for key, chapter in ask_ai({str(i): texts[i] for i in batch}, chapters_of(cert), generate).items():
                chapters[int(key)], sources[int(key)] = chapter, BY_AI
            on_progress(min(1.0, (start + BATCH_SIZE) / len(unsure)))

    df[CHAPTER] = [chapter or EXAMS[cert]["default_chapter"] for chapter in chapters]
    df[SOURCE] = sources
    return df


def merge_into_banks(cert: str, new_questions: pd.DataFrame) -> dict[str, int]:
    """依章節併入各科題庫；相同題目以新版為準。回傳 {題庫路徑: 合併後題數}。"""
    counts = {}
    for section in EXAMS[cert]["sections"]:
        added = new_questions[new_questions[CHAPTER].isin(section["chapters"])]
        if added.empty:
            continue

        current = bank_store.read_bank(section["bank"])
        frames = list(pd.read_excel(BytesIO(current), sheet_name=None).values()) if current else []
        merged = pd.concat([*frames, added], ignore_index=True).drop_duplicates(subset=[QUESTION], keep="last")

        output = BytesIO()
        with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
            for chapter in section["chapters"]:
                rows = merged[merged[CHAPTER] == chapter]
                if not rows.empty:
                    rows.to_excel(writer, sheet_name=chapter[:31], index=False)
        bank_store.write_bank(section["bank"], output.getvalue(), f"Merge {len(added)} questions")
        counts[section["bank"]] = len(merged)
    return counts
