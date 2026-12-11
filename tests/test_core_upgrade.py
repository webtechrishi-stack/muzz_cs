import os
from app import app
from core.db import init_db, ensure_daily_backup
from core.predictor import analyze_subject_trends
from core.rag import normalize_query, expand_query_terms, get_rag_context
from core.study_tools import review_flashcard_sm2


def test_query_normalization_and_synonyms():
    assert normalize_query("Sec. 173 & Reg. 23") == "Section 173 & Regulation 23"
    primary, broad = expand_query_terms("MR-3")
    assert "secretarial" in primary.lower()
    assert "204" in primary.lower()
    assert broad != ""


def test_predictor_scoring_structure():
    trends = analyze_subject_trends("531")
    assert trends["total_questions_analyzed"] > 0
    preds = trends["predictions"]
    assert len(preds) > 0
    for p in preds:
        assert 35 <= p["probability"] <= 96
        assert p["tier"] in ("Evergreen", "Amendment-driven", "Cyclical / Other")
        assert "appearances" in p and "total_marks" in p


def test_rag_sources_and_limited_grounding():
    ctx_532 = get_rag_context("532", "Sale Deed")
    assert ctx_532["limited_grounding"] is False
    assert len(ctx_532["sources"]) > 0

    ctx_536 = get_rag_context("536", "CIRP")
    assert ctx_536["limited_grounding"] is True


def test_migrations_and_backup_idempotent():
    init_db()
    init_db()
    ensure_daily_backup(keep=7)
    assert os.path.isdir("data/backups")


def test_health_and_input_validation():
    c = app.test_client()
    r = c.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"

    r_bad = c.post("/api/practice/generate", json={"subject_code": "999"})
    assert r_bad.status_code == 400

    r_empty = c.post("/api/practice/evaluate", json={"subject_code": "531", "user_answer": ""})
    assert r_empty.status_code == 400


def test_login_welcome_muskan():
    c = app.test_client()
    r_root = c.get("/")
    assert r_root.status_code == 302
    assert "/login" in r_root.headers["Location"]

    r_login = c.get("/login")
    assert r_login.status_code == 200
    assert b"Welcome, Muskan!" in r_login.data

    r_post = c.post("/login", data={"student_name": "Muskan"}, follow_redirects=True)
    assert r_post.status_code == 200
    assert b"Hi Muskan" in r_post.data


def test_mock_exam_ocr_sheets_validation_and_matching(monkeypatch):
    import io
    import json
    import app as app_mod

    c = app.test_client()

    # 1. Missing files -> 400
    r_no_file = c.post("/api/mock-exam/ocr-sheets", data={"questions_json": "[]"})
    assert r_no_file.status_code == 400

    # 2. Unsupported extension -> 400
    r_bad_ext = c.post(
        "/api/mock-exam/ocr-sheets",
        data={
            "files": (io.BytesIO(b"hello"), "notes.txt"),
            "questions_json": json.dumps([{"q_num": "Question 1", "marks": 20}]),
        },
        content_type="multipart/form-data",
    )
    assert r_bad_ext.status_code == 400

    # 3. Valid image + mocked Vision response matching out-of-order answers
    monkeypatch.setattr(
        app_mod,
        "transcribe_and_match_handwritten_sheets",
        lambda files_payload, questions: {
            "ok": True,
            "matched": [
                {"q_num": "Question 2", "pages": "1", "confidence": "high", "transcribed_text": "As per Section 173..."},
                {"q_num": "Question 1", "pages": "2", "confidence": "medium", "transcribed_text": "Board composition..."},
            ],
            "unmapped_notes": "",
        },
    )
    r_ok = c.post(
        "/api/mock-exam/ocr-sheets",
        data={
            "files": (io.BytesIO(b"\xff\xd8\xff\xe0fakejpg"), "page1.jpg"),
            "questions_json": json.dumps([
                {"q_num": "Question 1", "marks": 20, "topic": "Board"},
                {"q_num": "Question 2", "marks": 15, "topic": "Notice"},
            ]),
        },
        content_type="multipart/form-data",
    )
    assert r_ok.status_code == 200
    d = r_ok.get_json()
    assert d["ok"] is True
    assert len(d["matched"]) == 2
