import json
import pytest
from core.db import init_db
from core.rubric import (
    normalize_rubric_points,
    check_answer_structure,
    derive_or_load_rubric,
    grade_against_rubric,
    _call_json_with_retry,
)


def test_normalize_rubric_exact_sum_and_half_granularity():
    raw = [
        {"point": "Cite Sec 173", "marks": 2.3, "required_citation": "Section 173", "category": "law"},
        {"point": "Apply to facts", "marks": 3.2, "required_citation": None, "category": "application"},
        {"point": "Conclude", "marks": 1.1, "required_citation": None, "category": "bad_cat"},
    ]
    pts = normalize_rubric_points(raw, total_marks=10.0)
    total = sum(p["marks"] for p in pts)
    assert total == 10.0
    for p in pts:
        assert (p["marks"] * 2) % 1 == 0
    assert pts[2]["category"] == "law"


def test_normalize_rubric_reduces_when_over():
    raw = [
        {"point": "P1", "marks": 6.0, "category": "law"},
        {"point": "P2", "marks": 6.0, "category": "application"},
    ]
    pts = normalize_rubric_points(raw, total_marks=10.0)
    assert sum(p["marks"] for p in pts) == 10.0


def test_json_retry_recovers_on_second_attempt():
    calls = {"n": 0}

    def flaky_llm(prompt, temperature=0.1):
        calls["n"] += 1
        if calls["n"] == 1:
            return True, "{bad json"
        return True, json.dumps({"points": [{"point": "P1", "marks": 5}]})

    ok, data = _call_json_with_retry(
        flaky_llm,
        "test",
        lambda d: d["points"],
        temperature=0.1,
    )
    assert ok is True
    assert calls["n"] == 2
    assert len(data["points"]) == 1


def test_structure_check_case_study():
    ans = "Facts: X Ltd. called a meeting. Issue: Whether notice is valid. Under Section 173, 7 days notice is required. In the instant case, notice was short. Therefore, resolution is invalid."
    res = check_answer_structure(ans, "Case Study")
    assert res["missing"] == []


def test_structure_check_case_study_missing():
    ans = "Notice must be 7 days."
    res = check_answer_structure(ans, "Case Study")
    assert "application ('in the instant case')" in res["missing"]
    assert "conclusion" in res["missing"]


def test_structure_check_drafting():
    ans = "DEED OF SALE\nBetween Party A and Party B.\nWHEREAS the vendor is owner.\nNOW THIS DEED WITNESSETH...\nIN WITNESS WHEREOF signed.\nSCHEDULE OF PROPERTY"
    res = check_answer_structure(ans, "Drafting / Specimen")
    assert res["missing"] == []


def test_structure_check_short_answer():
    ans = "1. Under Section 149, independent directors hold office.\n2. Schedule IV sets code of conduct.\nConclusion: Compliance is mandatory."
    res = check_answer_structure(ans, "Short Note / Distinguish")
    assert res["missing"] == []


def test_rubric_caching_and_grading():
    from core.db import db_session
    from core.rubric import _question_hash
    calls = {"rubric": 0, "grade": 0}
    unique_q = "Unique Test Question for Phase 2 Caching Check 98765"
    with db_session() as conn:
        conn.execute("DELETE FROM question_rubrics WHERE question_hash = ?", (_question_hash(unique_q, 5.0),))

    def mock_llm(prompt, temperature=0.1):
        if "creating a strict marking scheme" in prompt:
            calls["rubric"] += 1
            return True, json.dumps({
                "total_marks": 5.0,
                "points": [
                    {"point": "Cite Section 173", "marks": 2.5, "required_citation": "Section 173", "category": "law"},
                    {"point": "Conclusion", "marks": 2.5, "required_citation": None, "category": "conclusion"},
                ],
            })
        calls["grade"] += 1
        return True, json.dumps({
            "point_scores": [
                {"point": "Cite Section 173", "category": "law", "marks_available": 2.5, "marks_awarded": 2.5, "evidence_quote": "Section 173", "reason": "Exact citation"},
                {"point": "Conclusion", "category": "conclusion", "marks_available": 2.5, "marks_awarded": 1.0, "evidence_quote": "not found", "reason": "Brief conclusion"},
            ],
            "verdict": "Good",
            "missing_points": [],
            "wrong_statements": [],
            "structure_feedback": "Good flow",
            "ca_to_cs_tip": "Cite SS-1",
            "improved_conclusion": "Therefore invalid.",
        })

    r1 = derive_or_load_rubric("531", unique_q, "Section 173 applies.", 5.0, "Case Study", mock_llm)
    r2 = derive_or_load_rubric("531", unique_q, "Section 173 applies.", 5.0, "Case Study", mock_llm)
    assert r2["cached"] is True
    assert calls["rubric"] == 1

    g = grade_against_rubric("531", unique_q, "Section 173 applies.", "Under Section 173, invalid.", r2, "Case Study", mock_llm)
    assert g["total_awarded"] == 3.5
    assert g["total_marks"] == 5.0
    assert g["point_scores"][0]["status"] == "full"
    assert g["point_scores"][1]["status"] == "partial"
    assert g["score_range"] == {"low": 3.0, "high": 4.0}
    assert "citation_report" in g


def test_migrations_idempotent():
    init_db()
    init_db()
