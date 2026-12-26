from io import BytesIO

import pandas as pd
import pytest

from services.exam_rules import EXAMS
from utils.bank_store import read_bank
from utils.data_loader import load_banks, normalize_answer, normalize_bank


def workbook(**sheets):
    output = BytesIO()
    with pd.ExcelWriter(output) as writer:
        for name, rows in sheets.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name, index=False)
    return output.getvalue()


@pytest.mark.parametrize("raw, expected", [
    (1, "A"), (2.0, "B"), ("(3)", "C"), ("四", "D"), ("b", "B"), ("C,A", "AC"), ("13", "AC"), (None, ""), ("?", ""),
])
def test_normalize_answer(raw, expected):
    assert normalize_answer(raw) == expected


def test_star_marks_the_answer_when_answer_column_is_missing():
    bank = normalize_bank(pd.DataFrame([{"題 目": "Q", "選項1": "甲", "選項2": "*乙"}]), "第一章")
    row = bank.iloc[0]
    assert (row["Answer"], row["Choices"], row["Tag"]) == ("B", [("A", "甲"), ("B", "乙")], "第一章")


def test_unusable_rows_are_dropped():
    rows = [
        {"題目": "可用", "選項一": "甲", "選項二": "乙", "正確選項": 1},
        {"題目": "沒有答案", "選項一": "甲", "選項二": "乙", "正確選項": None},
        {"題目": None, "選項一": "甲", "選項二": "乙", "正確選項": 1},
    ]
    assert normalize_bank(pd.DataFrame(rows))["Question"].tolist() == ["可用"]


def test_duplicate_ids_across_sheets_are_renumbered():
    row = {"編號": 1, "題目": "Q", "選項一": "甲", "選項二": "乙", "正確選項": 1}
    bank = load_banks([workbook(第一章=[row], 第二章=[row], 附錄=[row])])
    assert bank["ID"].tolist() == ["Q1", "Q2"]


@pytest.mark.parametrize("section", [s for e in EXAMS.values() for s in e["sections"]], ids=lambda s: s["name"])
def test_sample_banks_are_complete(section):
    bank = load_banks([read_bank(section["bank"])])
    assert not bank.empty
    assert set(bank["Tag"]) <= set(section["chapters"])
    assert (bank["Explanation"] != "").all()
