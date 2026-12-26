"""出題、計分與及格判定。全部是固定規則，不使用 AI。"""

import pandas as pd

from services.exam_rules import PASS_BY_SINGLE


def allocate(total: int, weights: list[int]) -> list[int]:
    """依比例分配題數（最大餘數法），總和必定等於 total。"""
    exact = [total * w / sum(weights) for w in weights]
    counts = [int(x) for x in exact]
    by_remainder = sorted(range(len(exact)), key=lambda i: exact[i] - counts[i], reverse=True)
    for i in by_remainder[: total - sum(counts)]:
        counts[i] += 1
    return counts


def build_practice_paper(bank: pd.DataFrame, count: int, shuffle: bool = True) -> list[dict]:
    picked = bank.sample(n=min(count, len(bank)))
    return (picked if shuffle else picked.sort_index()).to_dict("records")


def build_mock_paper(bank: pd.DataFrame, section: dict) -> list[dict]:
    """依章節配分抽題；沒有設定配分的科目，依題庫各章節的題數比例抽題。"""
    total = min(section["questions"], len(bank))
    groups = section.get("weights") or [(count, [tag]) for tag, count in bank["Tag"].value_counts().items()]

    picked = []
    for count, (_, chapters) in zip(allocate(total, [w for w, _ in groups]), groups):
        pool = bank[bank["Tag"].isin(chapters)]
        picked.append(pool.sample(n=min(count, len(pool))))
    paper = pd.concat(picked)

    # 某些章節題目不足時，用其他題目補滿
    if len(paper) < total:
        paper = pd.concat([paper, bank.drop(paper.index).sample(n=total - len(paper))])
    return paper.sample(frac=1).to_dict("records")


def is_correct(question: dict, answer: str) -> bool:
    """複選題必須完全相符；未作答視為錯誤。"""
    return bool(answer) and set(answer) == set(question["Answer"])


def grade(paper: list[dict], answers: dict[str, str]) -> dict:
    """answers 為 {題目 ID: 作答}，例如 {"1": "A", "2": "BC"}。"""
    wrong = [
        {**question, "YourAnswer": answers.get(question["ID"], "")}
        for question in paper
        if not is_correct(question, answers.get(question["ID"], ""))
    ]
    correct = len(paper) - len(wrong)
    return {
        "correct": correct,
        "total": len(paper),
        "score": int(100 * correct / len(paper) + 0.5) if paper else 0,
        "wrong": wrong,
    }


def judge(exam: dict, section_scores: dict[str, int]) -> dict:
    """依證照規則判定是否合格。"""
    total = sum(section_scores.values())
    reason = ""
    if total < exam["pass_total"]:
        reason = "未達及格分數" if exam["pass_mode"] == PASS_BY_SINGLE else "總分不足"
    elif exam["pass_mode"] != PASS_BY_SINGLE and min(section_scores.values()) < exam["pass_each"]:
        reason = "單科未達最低標準"
    return {"total_score": total, "section_scores": section_scores, "passed": not reason, "fail_reason": reason}
