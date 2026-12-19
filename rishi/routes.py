import csv
import io
import json
import os
from datetime import date, timedelta
from flask import Blueprint, Response, jsonify, render_template, request, session
from core.ai_engine import get_api_key
from core.db import db_session
from rishi.ai_interviewer import (
    ask_tech_mentor,
    evaluate_lab_submission,
    evaluate_system_design,
    generate_custom_interview_question,
)
from rishi.catalog import (
    COMPANY_TRACKS,
    CONCEPT_GUIDES,
    DESIGN_SCENARIOS,
    EXP_BANDS,
    seed_rishi_data,
)
from rishi.sandbox import execute_python_tests, execute_sandbox_sql

rishi_bp = Blueprint("rishi", __name__, url_prefix="/rishi")


@rishi_bp.context_processor
def inject_rishi_globals():
    exp_band = session.get("rishi_exp_band", "2-4")
    if exp_band not in EXP_BANDS:
        exp_band = "2-4"
    return {
        "exp_bands": EXP_BANDS,
        "current_band": exp_band,
        "company_tracks": COMPANY_TRACKS,
        "has_api_key": bool(get_api_key()),
        "current_model": os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    }


def _ensure_seeded():
    seed_rishi_data()


@rishi_bp.route("/")
def dashboard():
    _ensure_seeded()
    band = session.get("rishi_exp_band", "2-4")
    today_iso = date.today().isoformat()
    with db_session() as conn:
        q_counts = {
            r["domain"]: r["cnt"]
            for r in conn.execute("SELECT domain, COUNT(*) AS cnt FROM rishi_questions GROUP BY domain").fetchall()
        }
        attempts = [
            dict(r)
            for r in conn.execute("SELECT * FROM rishi_attempts ORDER BY created_at DESC LIMIT 8").fetchall()
        ]
        due_cards = conn.execute(
            "SELECT COUNT(*) FROM rishi_flashcards WHERE next_review_date <= ?",
            (today_iso,),
        ).fetchone()[0]
        domain_avgs = {
            r["domain"]: round(100.0 * r["avg_s"] / max(r["avg_m"], 1.0), 1)
            for r in conn.execute(
                "SELECT domain, AVG(score) AS avg_s, AVG(max_score) AS avg_m FROM rishi_attempts GROUP BY domain"
            ).fetchall()
        }
        daily_sql = conn.execute(
            "SELECT * FROM rishi_questions WHERE domain='SQL' AND exp_band=? LIMIT 1", (band,)
        ).fetchone()
        daily_py = conn.execute(
            "SELECT * FROM rishi_questions WHERE domain='Python' AND exp_band=? LIMIT 1", (band,)
        ).fetchone()

    return render_template(
        "rishi/dashboard.html",
        q_counts=q_counts,
        attempts=attempts,
        due_cards=due_cards,
        domain_avgs=domain_avgs,
        daily_sql=dict(daily_sql) if daily_sql else None,
        daily_py=dict(daily_py) if daily_py else None,
    )


@rishi_bp.route("/lab")
def lab_page():
    _ensure_seeded()
    band = session.get("rishi_exp_band", "2-4")
    slug = request.args.get("slug", "")
    with db_session() as conn:
        lab_qs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM rishi_questions WHERE domain IN ('SQL', 'Python') ORDER BY exp_band, domain"
            ).fetchall()
        ]
    selected = next((q for q in lab_qs if q["slug"] == slug), None)
    if not selected:
        selected = next((q for q in lab_qs if q["exp_band"] == band), lab_qs[0] if lab_qs else None)
    if selected:
        selected["hints"] = json.loads(selected.get("hints_json") or "[]")
        selected["test_cases"] = json.loads(selected.get("test_cases_json") or "[]")
    return render_template("rishi/lab.html", lab_questions=lab_qs, selected=selected)


@rishi_bp.route("/questions")
def questions_page():
    _ensure_seeded()
    domain = request.args.get("domain", "")
    band = request.args.get("band", "")
    where, params = [], []
    if domain:
        where.append("domain = ?")
        params.append(domain)
    if band:
        where.append("exp_band = ?")
        params.append(band)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    with db_session() as conn:
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM rishi_questions {where_sql} ORDER BY domain, exp_band", params).fetchall()]
    for r in rows:
        r["hints"] = json.loads(r.get("hints_json") or "[]")
    return render_template("rishi/questions.html", questions=rows, selected_domain=domain, selected_band=band)


@rishi_bp.route("/concepts")
def concepts_page():
    domain = request.args.get("domain", "")
    guides = [g for g in CONCEPT_GUIDES if not domain or g["domain"] == domain]
    return render_template("rishi/concepts.html", guides=guides, selected_domain=domain)


@rishi_bp.route("/design")
def design_page():
    return render_template("rishi/design.html", scenarios=DESIGN_SCENARIOS)


@rishi_bp.route("/mentor")
def mentor_page():
    return render_template("rishi/mentor.html")


@rishi_bp.route("/mock")
def mock_page():
    _ensure_seeded()
    band = session.get("rishi_exp_band", "2-4")
    with db_session() as conn:
        qs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM rishi_questions WHERE exp_band = ? ORDER BY domain LIMIT 4",
                (band,),
            ).fetchall()
        ]
    return render_template("rishi/mock.html", mock_questions=qs)


@rishi_bp.route("/tracker")
def tracker_page():
    _ensure_seeded()
    today_iso = date.today().isoformat()
    with db_session() as conn:
        attempts = [dict(r) for r in conn.execute("SELECT * FROM rishi_attempts ORDER BY created_at DESC LIMIT 20").fetchall()]
        due_cards = [dict(r) for r in conn.execute("SELECT * FROM rishi_flashcards WHERE next_review_date <= ? ORDER BY id DESC", (today_iso,)).fetchall()]
        total_cards = conn.execute("SELECT COUNT(*) FROM rishi_flashcards").fetchone()[0]
    return render_template("rishi/tracker.html", attempts=attempts, due_cards=due_cards, total_cards=total_cards)


# ---------------- JSON APIs ----------------

@rishi_bp.route("/api/exp-band", methods=["POST"])
def api_set_exp_band():
    data = request.get_json(force=True) or {}
    band = data.get("exp_band", "2-4")
    if band not in EXP_BANDS:
        return jsonify({"error": "Invalid experience band"}), 400
    session["rishi_exp_band"] = band
    return jsonify({"ok": True, "exp_band": band})


@rishi_bp.route("/api/sql/run", methods=["POST"])
def api_sql_run():
    data = request.get_json(force=True) or {}
    return jsonify(execute_sandbox_sql(data.get("sql", "")))


@rishi_bp.route("/api/python/run", methods=["POST"])
def api_python_run():
    data = request.get_json(force=True) or {}
    slug = data.get("slug", "")
    code = data.get("code", "")
    test_cases = data.get("test_cases") or []
    if not test_cases and slug:
        with db_session() as conn:
            row = conn.execute("SELECT test_cases_json FROM rishi_questions WHERE slug=?", (slug,)).fetchone()
            if row:
                test_cases = json.loads(row["test_cases_json"] or "[]")
    return jsonify(execute_python_tests(code, test_cases))


@rishi_bp.route("/api/evaluate", methods=["POST"])
def api_evaluate_lab():
    data = request.get_json(force=True) or {}
    domain = data.get("domain", "SQL")
    band = data.get("exp_band") or session.get("rishi_exp_band", "2-4")
    title = data.get("title", "Lab Submission")
    prompt_txt = data.get("prompt", "")
    user_code = (data.get("submission") or "").strip()
    ref_sol = data.get("solution", "")
    slug = data.get("slug", "")
    if not user_code:
        return jsonify({"error": "Please write a SQL query or Python solution first."}), 400

    res = evaluate_lab_submission(domain, band, title, prompt_txt, user_code, ref_sol)
    with db_session() as conn:
        conn.execute(
            """INSERT INTO rishi_attempts (question_slug, domain, exp_band, title, submission, score, max_score, rubric_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (slug, domain, band, title, user_code[:3000], float(res.get("score") or 0), float(res.get("max_score") or 10), json.dumps(res)),
        )
    return jsonify(res)


@rishi_bp.route("/api/questions/generate", methods=["POST"])
def api_generate_question():
    data = request.get_json(force=True) or {}
    domain = data.get("domain", "GenAI")
    band = data.get("exp_band") or session.get("rishi_exp_band", "2-4")
    track = data.get("company_track", "MAANG / Big Tech")
    topic = (data.get("topic") or "").strip()
    return jsonify(generate_custom_interview_question(domain, band, track, topic))


@rishi_bp.route("/api/design/evaluate", methods=["POST"])
def api_evaluate_design():
    data = request.get_json(force=True) or {}
    band = data.get("exp_band") or session.get("rishi_exp_band", "2-4")
    title = data.get("title", "System Design")
    prompt_txt = data.get("prompt", "")
    user_design = (data.get("submission") or "").strip()
    if not user_design:
        return jsonify({"error": "Please write your architecture or debugging walkthrough first."}), 400

    res = evaluate_system_design(band, title, prompt_txt, user_design)
    with db_session() as conn:
        conn.execute(
            """INSERT INTO rishi_attempts (question_slug, domain, exp_band, title, submission, score, max_score, rubric_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("", "System Design", band, title, user_design[:4000], float(res.get("score") or 0), float(res.get("max_score") or 35), json.dumps(res)),
        )
    return jsonify(res)


@rishi_bp.route("/api/mentor/chat", methods=["POST"])
def api_mentor_chat():
    data = request.get_json(force=True) or {}
    msg = (data.get("message") or "").strip()
    band = data.get("exp_band") or session.get("rishi_exp_band", "2-4")
    domain = data.get("domain", "All")
    sid = data.get("session_id")
    if not msg:
        return jsonify({"error": "Message cannot be empty."}), 400

    with db_session() as conn:
        if not sid:
            cur = conn.execute(
                "INSERT INTO rishi_chat_sessions (title, exp_band, domain) VALUES (?, ?, ?)",
                (msg[:55], band, domain),
            )
            sid = cur.lastrowid
        hist = [
            dict(r)
            for r in conn.execute("SELECT role, content FROM rishi_chat_messages WHERE session_id=? ORDER BY id ASC", (sid,)).fetchall()
        ]
        conn.execute("INSERT INTO rishi_chat_messages (session_id, role, content) VALUES (?, 'user', ?)", (sid, msg))

    reply = ask_tech_mentor(msg, band, domain, hist)
    with db_session() as conn:
        conn.execute("INSERT INTO rishi_chat_messages (session_id, role, content) VALUES (?, 'assistant', ?)", (sid, reply))
        conn.execute("UPDATE rishi_chat_sessions SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (sid,))

    return jsonify({"session_id": sid, "reply": reply})


@rishi_bp.route("/api/flashcards/review", methods=["POST"])
def api_rishi_review_fc():
    data = request.get_json(force=True) or {}
    card_id = int(data.get("card_id"))
    q = max(0, min(5, int(data.get("quality", 3))))
    with db_session() as conn:
        row = conn.execute("SELECT * FROM rishi_flashcards WHERE id=?", (card_id,)).fetchone()
        if not row:
            return jsonify({"error": "Not found"}), 404
        ef = float(row["ease_factor"] or 2.5)
        reps = int(row["repetitions"] or 0)
        interval = int(row["interval_days"] or 1)
        if q < 3:
            reps, interval = 0, 1
        else:
            interval = 1 if reps == 0 else (6 if reps == 1 else max(1, round(interval * ef)))
            reps += 1
        ef = max(1.3, round(ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), 2))
        next_dt = (date.today() + timedelta(days=interval)).isoformat()
        conn.execute(
            "UPDATE rishi_flashcards SET ease_factor=?, interval_days=?, repetitions=?, next_review_date=? WHERE id=?",
            (ef, interval, reps, next_dt, card_id),
        )
    return jsonify({"ok": True, "next_review_date": next_dt})


@rishi_bp.route("/api/flashcards/export.csv")
def api_rishi_export_fc():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Front", "Back", "Tags"])
    with db_session() as conn:
        for r in conn.execute("SELECT * FROM rishi_flashcards ORDER BY domain, id").fetchall():
            w.writerow([r["front"], r["back"], f"Rishi_{r['domain']} exp_{r['exp_band']}"])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=rishi_aide_flashcards.csv"},
    )
