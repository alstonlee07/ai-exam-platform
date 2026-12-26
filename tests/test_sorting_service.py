import json
from io import BytesIO

import pandas as pd
import pytest

from services import sorting_service as sorting
from services.exam_rules import EXAMS
from services.sorting_service import CHAPTER, SOURCE, classify, load_keywords, match_keywords, merge_into_banks


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr(sorting.time, "sleep", lambda seconds: None)


def sheet(*questions):
    return {"題目": pd.DataFrame({"題目": questions})}


@pytest.mark.parametrize("cert", EXAMS)
def test_every_chapter_has_keywords(cert):
    assert all(load_keywords(cert).values())


def test_keywords_need_a_clear_winner():
    keywords = {"甲": ["一", "二"], "乙": ["三", "四"]}
    assert match_keywords("一二", keywords) == "甲"
    assert match_keywords("一", keywords) is None
    assert match_keywords("一二三四", keywords) is None


def test_ai_is_only_asked_about_unclear_questions():
    prompts = []

    def generate(prompt):
        prompts.append(prompt)
        return json.dumps([{"id": "1", "chapter": "保險契約"}, {"id": "2", "chapter": "不存在的章節名稱"}])

    result = classify("人身", sheet("業務員的招攬行為", "雙方誠信", "無法判斷", None), generate)
    assert result[SOURCE].tolist() == ["關鍵字", "AI判斷", "待確認"]
    assert result[CHAPTER].tolist() == ["保險業務員相關法規及規定", "保險契約", "投保實務與行銷"]
    assert len(prompts) == 1 and "招攬" not in prompts[0]


def test_ai_failure_is_flagged_instead_of_guessed():
    def broken(prompt):
        raise RuntimeError("API 忙碌")

    assert classify("人身", sheet("雙方誠信"), broken)[SOURCE].tolist() == ["待確認"]


def test_large_files_are_sent_in_batches():
    sizes = []

    def generate(prompt):
        ids = [line[3:-1] for line in prompt.splitlines() if line.startswith("ID ")]
        sizes.append(len(ids))
        return json.dumps([{"id": i, "chapter": "所得稅"} for i in ids])

    result = classify("人身", sheet(*[f"題{i}" for i in range(23)]), generate)
    assert sizes == [10, 10, 3]
    assert set(result[SOURCE]) == {"AI判斷"}


def test_missing_question_column_is_reported():
    with pytest.raises(ValueError, match="題目"):
        classify("人身", {"a": pd.DataFrame({"x": [1]})})


def test_merge_replaces_same_question_and_keeps_others(monkeypatch):
    files = {}
    monkeypatch.setattr(sorting.bank_store, "read_bank", files.get)
    monkeypatch.setattr(sorting.bank_store, "write_bank", lambda path, content, message: files.update({path: content}))

    def rows(**answers):
        return pd.DataFrame({"題目": answers.keys(), "正確選項": answers.values(), CHAPTER: "所得稅"})

    merge_into_banks("人身", rows(甲=1, 乙=1))
    counts = merge_into_banks("人身", rows(乙=2, 丙=3))
    path = "bank/人身/人身_保險法規.xlsx"
    saved = pd.read_excel(BytesIO(files[path]), sheet_name="所得稅")
    assert counts == {path: 3}
    assert dict(zip(saved["題目"], saved["正確選項"])) == {"甲": 1, "乙": 2, "丙": 3}
