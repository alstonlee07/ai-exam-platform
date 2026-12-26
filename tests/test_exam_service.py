import pandas as pd
import pytest

from services.exam_rules import EXAMS
from services.exam_service import allocate, build_mock_paper, grade, judge


def question(id, answer, tag="甲"):
    return {"ID": id, "Question": id, "Answer": answer, "Tag": tag}


@pytest.mark.parametrize("total, weights, expected", [
    (100, [40, 40, 20], [40, 40, 20]),
    (50, [28, 28, 22, 22], [14, 14, 11, 11]),
    (10, [1, 1, 1], [4, 3, 3]),
])
def test_allocate_always_adds_up(total, weights, expected):
    assert allocate(total, weights) == expected


def test_grade_counts_unanswered_and_partial_answers_as_wrong():
    paper = [question("1", "A"), question("2", "AC"), question("3", "AC"), question("4", "B")]
    result = grade(paper, {"1": "A", "2": "CA", "3": "A"})
    assert (result["correct"], result["total"], result["score"]) == (2, 4, 50)
    assert [(q["ID"], q["YourAnswer"]) for q in result["wrong"]] == [("3", "A"), ("4", "")]


@pytest.mark.parametrize("cert, scores, passed, reason", [
    ("人身", {"保險法規": 80, "保險實務": 60}, True, ""),
    ("人身", {"保險法規": 79, "保險實務": 60}, False, "總分不足"),
    ("人身", {"保險法規": 95, "保險實務": 59}, False, "單科未達最低標準"),
    ("外幣", {"外幣": 70}, True, ""),
    ("外幣", {"外幣": 69}, False, "未達及格分數"),
])
def test_judge(cert, scores, passed, reason):
    result = judge(EXAMS[cert], scores)
    assert (result["passed"], result["fail_reason"]) == (passed, reason)


def bank(**counts):
    return pd.DataFrame([question(f"{tag}{i}", "A", tag) for tag, n in counts.items() for i in range(n)])


def test_mock_paper_follows_chapter_weights():
    section = {"questions": 10, "weights": [(70, ["甲"]), (30, ["乙"])]}
    paper = build_mock_paper(bank(甲=50, 乙=50), section)
    assert [q["Tag"] for q in paper].count("甲") == 7
    assert len({q["ID"] for q in paper}) == 10


def test_mock_paper_fills_up_when_a_chapter_is_short():
    section = {"questions": 10, "weights": [(50, ["甲"]), (50, ["乙"])]}
    paper = build_mock_paper(bank(甲=50, 乙=2), section)
    assert len({q["ID"] for q in paper}) == 10


def test_mock_paper_without_weights_follows_bank_ratio():
    paper = build_mock_paper(bank(甲=80, 乙=20), {"questions": 10})
    assert [q["Tag"] for q in paper].count("甲") == 8


@pytest.mark.parametrize("cert", EXAMS)
def test_weighted_chapters_cover_every_chapter_once(cert):
    for section in EXAMS[cert]["sections"]:
        if "weights" in section:
            weighted = [chapter for _, chapters in section["weights"] for chapter in chapters]
            assert sorted(weighted) == sorted(section["chapters"])
            assert sum(weight for weight, _ in section["weights"]) == 100
