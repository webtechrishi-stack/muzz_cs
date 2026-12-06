import json
import os
import random
from datetime import date
import logging
from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
from config import SUBJECTS, EXAM_SESSIONS_ORDER
from core.db import init_db, get_corpus_stats, db_session
from core.rag import search_questions, search_knowledge, get_rag_context, get_chunk_by_id
from core.predictor import analyze_subject_trends
from core.study_tools import (
    get_weak_topics_summary,
    generate_last_week_plan,
    generate_flashcards_from_corpus,
    review_flashcard_sm2,
    export_flashcards_anki_csv,
    find_linked_pyqs_for_amendment,
)
from core.ai_engine import (
    get_api_key,
    save_api_key,
    generate_practice_question,
    evaluate_student_answer,
    predict_dec2026_questions,
    summarize_amendments,
    generate_mock_paper,
    draft_unofficial_pyq_answer,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "cs-dec-2026-secret-key")
init_db()


def _valid_subject(code: str) -> str:
    return code if code in SUBJECTS else "531"


@app.context_processor
def inject_globals():
    return {
        "subjects": SUBJECTS,
        "sessions_order": EXAM_SESSIONS_ORDER,
        "has_api_key": bool(get_api_key()),
        "current_model": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
        "student_name": session.get("student_name", "Muskan"),
    }


MOTIVATIONS = [
    "You've already conquered tough CA exams, Muskan — one focused chapter at a time, CS Professional December 2026 is yours! ✨",
    "Small daily wins build big exam-hall confidence. Breathe, focus on the provisions, and shine this December! 🌟",
    "CA + CS is a powerhouse combination, Muskan. Every section you revise today brings you closer to adding CS to your name! 💪",
    "Consistency beats intensity. Trust your preparation, write with crisp ICSI structure, and ace December 2026! 🚀",
]


@app.route("/login", methods=["GET", "POST"])
def login_page():
    if request.method == "POST":
        name = (request.form.get("student_name") or "Muskan").strip() or "Muskan"
        session["welcomed"] = True
        session["student_name"] = name
        return redirect(url_for("dashboard"))
    return render_template("login.html", motivation=random.choice(MOTIVATIONS))


@app.route("/logout")
def logout_page():
    session.pop("welcomed", None)
    return redirect(url_for("login_page"))


@app.route("/")
def dashboard():
    if not session.get("welcomed"):
        return redirect(url_for("login_page"))
    stats = get_corpus_stats()
    group1 = [s for s in SUBJECTS.values() if s["group"] == "Group 1"]
    group2 = [s for s in SUBJECTS.values() if s["group"] == "Group 2"]

    with db_session() as conn:
        subj_counts = {
            r["subject_code"]: r["cnt"]
            for r in conn.execute(
                "SELECT subject_code, COUNT(*) as cnt FROM questions GROUP BY subject_code"
            ).fetchall()
        } if stats["total_questions"] > 0 else {}
        recent_practice = conn.execute(
            "SELECT * FROM practice_history ORDER BY created_at DESC LIMIT 5"
        ).fetchall() if stats["total_questions"] > 0 else []

    return render_template(
        "dashboard.html",
        stats=stats,
        group1=group1,
        group2=group2,
        subj_counts=subj_counts,
        recent_practice=[dict(r) for r in recent_practice],
    )


@app.route("/pyqs")
def pyq_explorer():
    subject_code = request.args.get("subject", "")
    session = request.args.get("session", "")
    q_type = request.args.get("q_type", "")
    query = request.args.get("q", "").strip()

    results = search_questions(
        query=query,
        subject_code=subject_code,
        session=session,
        q_type=q_type,
        limit=40,
    )
    return render_template(
        "pyq_explorer.html",
        results=results,
        selected_subject=subject_code,
        selected_session=session,
        selected_type=q_type,
        query=query,
    )


@app.route("/practice")
def practice_studio():
    subject_code = request.args.get("subject", "531")
    if subject_code not in SUBJECTS:
        subject_code = "531"
    topic = request.args.get("topic", "")
    with db_session() as conn:
        history = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM practice_history ORDER BY created_at DESC LIMIT 10"
            ).fetchall()
        ]
    return render_template(
        "practice.html",
        selected_subject=subject_code,
        selected_topic=topic,
        history=history,
    )


@app.route("/predictor")
def predictor_page():
    subject_code = request.args.get("subject", "531")
    if subject_code not in SUBJECTS:
        subject_code = "531"
    trends = analyze_subject_trends(subject_code)
    return render_template(
        "predictor.html",
        selected_subject=subject_code,
        trends=trends,
    )


@app.route("/amendments")
def amendments_page():
    subject_code = request.args.get("subject", "531")
    query = request.args.get("q", "").strip()
    chunks = search_knowledge(query, subject_code=subject_code, doc_type="amendment", limit=20)
    for c in chunks:
        c["linked_pyqs"] = find_linked_pyqs_for_amendment(subject_code, c["content"], limit=2)
    return render_template(
        "amendments.html",
        selected_subject=subject_code,
        query=query,
        chunks=chunks,
    )


@app.route("/study-hub")
def study_hub_page():
    weak_topics = get_weak_topics_summary()
    today_iso = date.today().isoformat()
    with db_session() as conn:
        plan_items = [dict(r) for r in conn.execute("SELECT * FROM study_plan_items ORDER BY plan_date ASC, id ASC").fetchall()]
        due_cards = [dict(r) for r in conn.execute("SELECT * FROM flashcards WHERE next_review_date <= ? ORDER BY next_review_date ASC, id DESC LIMIT 20", (today_iso,)).fetchall()]
        total_cards = conn.execute("SELECT COUNT(*) FROM flashcards").fetchone()[0]
    return render_template(
        "study_hub.html",
        weak_topics=weak_topics,
        plan_items=plan_items,
        due_cards=due_cards,
        total_cards=total_cards,
        default_exam_date="2026-12-21",
    )


@app.route("/api/bookmarks/export.md")
def api_export_bookmarks_md():
    with db_session() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM bookmarks ORDER BY subject_code, created_at DESC").fetchall()]
    lines = ["# CS Professional (Dec 2026) — Last-Day Revision Pack\n"]
    for b in items:
        lines.append(f"## [{b['subject_code']}] {b['title']} ({b['source_tag']})")
        lines.append(f"\n**Question:**\n{b['question_text']}\n")
        if b.get("answer_text"):
            lines.append(f"**Model / Guideline Answer:**\n{b['answer_text']}\n")
        lines.append("---\n")
    return Response(
        "\n".join(lines),
        mimetype="text/markdown",
        headers={"Content-Disposition": "attachment; filename=CS_Dec2026_Revision_Pack.md"},
    )


@app.route("/api/planner/generate", methods=["POST"])
def api_generate_plan():
    data = request.get_json(force=True)
    exam_date = data.get("exam_date", "2026-12-21")
    hours = float(data.get("hours_per_day") or 8.0)
    items = generate_last_week_plan(exam_date, hours)
    return jsonify({"ok": True, "items": items})


@app.route("/api/planner/toggle", methods=["POST"])
def api_toggle_plan():
    data = request.get_json(force=True)
    item_id = int(data.get("id"))
    completed = 1 if data.get("completed") else 0
    with db_session() as conn:
        conn.execute("UPDATE study_plan_items SET completed=? WHERE id=?", (completed, item_id))
    return jsonify({"ok": True})


@app.route("/api/flashcards/generate", methods=["POST"])
def api_generate_flashcards():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    cards = generate_flashcards_from_corpus(subject_code)
    return jsonify({"ok": True, "count": len(cards), "cards": cards})


@app.route("/api/flashcards/review", methods=["POST"])
def api_review_flashcard():
    data = request.get_json(force=True)
    card_id = int(data.get("card_id"))
    quality = int(data.get("quality", 3))
    updated = review_flashcard_sm2(card_id, quality)
    if not updated:
        return jsonify({"error": "Flashcard not found"}), 404
    return jsonify(updated)


@app.route("/api/flashcards/export.csv")
def api_export_flashcards_csv():
    subject_code = request.args.get("subject", "")
    csv_data = export_flashcards_anki_csv(subject_code)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cs_prof_flashcards_anki.csv"},
    )


@app.route("/bookmarks")
def bookmarks_page():
    with db_session() as conn:
        items = [
            dict(r)
            for r in conn.execute("SELECT * FROM bookmarks ORDER BY created_at DESC").fetchall()
        ]
    return render_template("bookmarks.html", bookmarks=items)


@app.route("/mock-exam")
def mock_exam_page():
    subject_code = request.args.get("subject", "531")
    if subject_code not in SUBJECTS:
        subject_code = "531"
    return render_template("mock_exam.html", selected_subject=subject_code)


# ---------------- JSON APIs ----------------

@app.route("/api/practice/generate", methods=["POST"])
def api_practice_generate():
    data = request.get_json(force=True) or {}
    subject_code = data.get("subject_code", "531")
    if subject_code not in SUBJECTS:
        return jsonify({"error": f"Unknown subject_code: {subject_code}"}), 400
    topic = (data.get("topic") or "").strip() or SUBJECTS[subject_code]["key_topics"][0]
    question_type = data.get("question_type", "Case Study")
    difficulty = data.get("difficulty", "Exam Standard")
    regenerate = bool(data.get("regenerate", False))

    rag_ctx = get_rag_context(subject_code, topic)
    result = generate_practice_question(subject_code, topic, question_type, difficulty, rag_ctx, regenerate=regenerate)
    return jsonify(result)


@app.route("/api/practice/evaluate", methods=["POST"])
def api_practice_evaluate():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    topic = data.get("topic", "")
    question_type = data.get("question_type", "Case Study")
    total_marks = float(data.get("marks") or 10.0)
    question_text = data.get("question_text", "")
    model_answer = data.get("model_answer", "")
    user_answer = data.get("user_answer", "").strip()

    if not user_answer:
        return jsonify({"error": "Please write an answer before submitting for evaluation."}), 400

    feedback = evaluate_student_answer(
        subject_code=subject_code,
        question_text=question_text,
        model_answer=model_answer,
        user_answer=user_answer,
        question_type=question_type,
        total_marks=total_marks,
    )

    with db_session() as conn:
        conn.execute(
            """INSERT INTO practice_history
            (subject_code, topic, question_type, prompt_question, user_answer, ai_feedback, score_estimate, rubric_result_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                subject_code,
                topic,
                question_type,
                question_text[:1500],
                user_answer[:3000],
                str(feedback.get("verdict", "")),
                str(feedback.get("score_estimate", "")),
                json.dumps(feedback),
            ),
        )
    return jsonify(feedback)


@app.route("/api/predictor/trends/<subject_code>")
def api_predictor_trends(subject_code):
    return jsonify(analyze_subject_trends(subject_code))


@app.route("/api/syllabus/toggle", methods=["POST"])
def api_syllabus_toggle():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    topic = data.get("topic", "").strip()
    completed = 1 if data.get("completed") else 0
    if not topic:
        return jsonify({"error": "Missing topic"}), 400
    with db_session() as conn:
        conn.execute(
            """INSERT INTO syllabus_progress (subject_code, topic, completed, updated_at)
               VALUES (?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(subject_code, topic) DO UPDATE SET completed=excluded.completed, updated_at=CURRENT_TIMESTAMP""",
            (subject_code, topic, completed),
        )
    return jsonify({"ok": True, "completed": bool(completed)})


@app.route("/api/predictor/ai-predict", methods=["POST"])
def api_predictor_ai_predict():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    trends = analyze_subject_trends(subject_code)
    top_topics = " ".join(p["topic"] for p in trends.get("predictions", [])[:4])
    rag_ctx = get_rag_context(subject_code, top_topics)
    result = predict_dec2026_questions(subject_code, trends, rag_ctx)
    return jsonify(result)


@app.route("/api/amendments/summarize", methods=["POST"])
def api_amendments_summarize():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    chunks = search_knowledge("", subject_code=subject_code, doc_type="amendment", limit=10)
    return jsonify(summarize_amendments(subject_code, chunks))


@app.route("/api/mock-exam/generate", methods=["POST"])
def api_mock_exam_generate():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    trends = analyze_subject_trends(subject_code)
    top_topics = " ".join(p["topic"] for p in trends.get("predictions", [])[:5])
    rag_ctx = get_rag_context(subject_code, top_topics)
    return jsonify(generate_mock_paper(subject_code, trends, rag_ctx))


@app.route("/api/mock-exam/submit", methods=["POST"])
def api_mock_exam_submit():
    data = request.get_json(force=True)
    subject_code = data.get("subject_code", "531")
    answers = data.get("answers") or []
    results = []
    total_awarded = 0.0
    total_marks = 0.0
    weak_topics = []

    for item in answers:
        m = float(item.get("marks") or 15.0)
        total_marks += m
        ua = (item.get("user_answer") or "").strip()
        topic = item.get("topic") or "General"
        if not ua:
            results.append({
                "q_num": item.get("q_num"),
                "topic": topic,
                "marks": m,
                "awarded": 0.0,
                "verdict": "Unattempted",
            })
            weak_topics.append(topic)
            continue

        fb = evaluate_student_answer(
            subject_code=subject_code,
            question_text=item.get("question_text", ""),
            model_answer=item.get("marking_key", ""),
            user_answer=ua,
            question_type="Case Study",
            total_marks=m,
        )
        aw = float(fb.get("total_awarded") or 0.0)
        total_awarded += aw
        if aw < m * 0.5:
            weak_topics.append(topic)

        with db_session() as conn:
            conn.execute(
                """INSERT INTO practice_history
                (subject_code, topic, question_type, prompt_question, user_answer, ai_feedback, score_estimate, rubric_result_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    subject_code,
                    topic,
                    "Mock Exam",
                    (item.get("question_text") or "")[:1500],
                    ua[:3000],
                    str(fb.get("verdict", "")),
                    str(fb.get("score_estimate", "")),
                    json.dumps(fb),
                ),
            )
        results.append({
            "q_num": item.get("q_num"),
            "topic": topic,
            "marks": m,
            "awarded": aw,
            "verdict": fb.get("verdict", ""),
            "score_range": fb.get("score_range"),
            "missing_points": fb.get("missing_points", []),
        })

    pct = round(100.0 * total_awarded / max(total_marks, 1.0), 1)
    return jsonify({
        "total_awarded": round(total_awarded, 1),
        "total_marks": round(total_marks, 1),
        "percentage": pct,
        "question_results": results,
        "weak_topics": list(dict.fromkeys(weak_topics)),
    })


@app.route("/api/bookmarks", methods=["POST"])
def api_add_bookmark():
    data = request.get_json(force=True)
    with db_session() as conn:
        cur = conn.execute(
            """INSERT INTO bookmarks (subject_code, title, source_tag, question_text, answer_text, note)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                data.get("subject_code", "531"),
                data.get("title", "Bookmarked Question")[:180],
                data.get("source_tag", ""),
                data.get("question_text", ""),
                data.get("answer_text", ""),
                data.get("note", ""),
            ),
        )
        bid = cur.lastrowid
    return jsonify({"ok": True, "id": bid})


@app.route("/api/bookmarks/<int:bookmark_id>", methods=["DELETE"])
def api_delete_bookmark(bookmark_id):
    with db_session() as conn:
        conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
    return jsonify({"ok": True})


@app.route("/api/settings/api-key", methods=["POST"])
def api_save_key():
    data = request.get_json(force=True)
    key = data.get("api_key", "").strip()
    model = data.get("model", "gemini-2.5-flash").strip()
    if not key:
        return jsonify({"error": "API key cannot be empty."}), 400
    save_api_key(key, model)
    return jsonify({"ok": True, "has_api_key": True, "model": model})


@app.route("/api/chunks/<int:chunk_id>")
def api_get_chunk(chunk_id):
    chunk = get_chunk_by_id(chunk_id)
    if not chunk:
        return jsonify({"error": "Chunk not found"}), 404
    return jsonify(chunk)


@app.route("/api/pyqs/<int:q_id>/draft-answer", methods=["POST"])
def api_draft_pyq_answer(q_id):
    with db_session() as conn:
        row = conn.execute("SELECT * FROM questions WHERE id = ?", (q_id,)).fetchone()
    if not row:
        return jsonify({"error": "Question not found"}), 404
    q = dict(row)
    rag_ctx = get_rag_context(q["subject_code"], q["question_text"][:250])
    return jsonify(draft_unofficial_pyq_answer(q, rag_ctx))


@app.route("/health")
@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "stats": get_corpus_stats(), "has_api_key": bool(get_api_key())})


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
