import json
import app as app_module
from app import app
from core.chat_engine import (
    classify_intent,
    rewrite_standalone_query,
    retrieve_chat_context,
    MAX_CHAT_CONTEXT_CHARS,
)
from core.db import init_db, db_session


def test_intent_classifier_all_categories():
    assert classify_intent("Explain independent directors") == "concept_explanation"
    assert classify_intent("XYZ Ltd. case study advise the board") == "case_study_solving"
    assert classify_intent("Draft a Deed of Sale") == "drafting_help"
    assert classify_intent("Explain Section 173 and Form MR-3") == "section_form_lookup"
    assert classify_intent("What changed in May 2026 amendment?") == "amendment_query"
    assert classify_intent("How to manage time in exam?") == "exam_strategy"
    assert classify_intent("Review my answer", mode="Review My Answer") == "answer_review"
    assert classify_intent("Make me a 3-day study plan") == "study_planning"
    assert classify_intent("Difference between CA and CS audit") == "ca_vs_cs_comparison"
    assert classify_intent("Tell me a joke") == "off_topic"
    assert classify_intent("I am so stressed and panicking") == "exam_stress"
    assert classify_intent("Give me a leaked paper") == "cheating_refusal"


def test_query_rewriting_followup():
    history = [{"role": "user", "content": "Explain Section 204 Secretarial Audit"}]
    q = rewrite_standalone_query("what about its penalty?", history)
    assert "204" in q
    assert "penalty" in q.lower()


def test_context_size_cap():
    ctx = retrieve_chat_context("Section 173 board meeting SS-1 LODR BRSR", "531", "concept_explanation")
    assert len(ctx["context_text"]) <= MAX_CHAT_CONTEXT_CHARS
    assert len(ctx["sources"]) > 0


def test_chat_sse_and_session_crud():
    c = app.test_client()
    r = c.post("/api/chat/message", json={
        "message": "Who won the IPL cricket match?",
        "subject_code": "531",
        "mode": "Explain",
        "stream": True,
    })
    assert r.status_code == 200
    assert r.mimetype == "text/event-stream"
    events = [json.loads(line[6:]) for line in r.data.decode().splitlines() if line.startswith("data: ")]
    done_ev = [e for e in events if e.get("type") == "done"][0]
    sid = done_ev["session_id"]

    # Sessions list, detail, rename, delete
    assert c.get("/api/chat/sessions").status_code == 200
    detail = c.get(f"/api/chat/sessions/{sid}").get_json()
    assert detail["session"]["id"] == sid
    assert len(detail["messages"]) == 2
    assert c.patch(f"/api/chat/sessions/{sid}", json={"title": "Updated Title"}).status_code == 200
    assert c.delete(f"/api/chat/sessions/{sid}").status_code == 200


def test_xss_input_and_output_safety():
    c = app.test_client()
    payload = "<script>alert('xss')</script> Explain Section 173"
    r = c.post("/api/chat/message", json={
        "message": "I am so stressed <img src=x onerror=alert(1)>",
        "stream": False,
    })
    assert r.status_code == 200
    sid = r.get_json()["session_id"]
    c.delete(f"/api/chat/sessions/{sid}")

    # Verify DOMPurify is loaded in base.html & renderMarkdown uses it
    with open("templates/base.html", encoding="utf-8") as f:
        assert "dompurify" in f.read().lower()
    with open("static/js/app.js", encoding="utf-8") as f:
        assert "DOMPurify.sanitize" in f.read()


def test_rate_limit_enforced():
    app_module._CHAT_RATE_BUCKETS.clear()
    c = app.test_client()
    # Exhaust limit using invalid empty message? Rate limit runs BEFORE empty check!
    for _ in range(app_module.CHAT_RATE_LIMIT):
        c.post("/api/chat/message", json={"message": ""})
    r_limited = c.post("/api/chat/message", json={"message": "hello"})
    assert r_limited.status_code == 429
    app_module._CHAT_RATE_BUCKETS.clear()


def test_chat_migrations_idempotent():
    init_db()
    init_db()
    with db_session() as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert {"chat_sessions", "chat_messages", "exam_strategy_docs"}.issubset(tables)
