import csv
import io
import json
import re
from datetime import date, datetime, timedelta
from config import SUBJECTS
from core.db import db_session
from core.rag import search_questions
from core.citation_check import verify_citations, extract_citations


def get_weak_topics_summary() -> list[dict]:
    """Aggregate practice_history by subject & topic to surface weak areas and daily suggestions."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT subject_code, topic, score_estimate, rubric_result_json, created_at FROM practice_history ORDER BY created_at DESC"
        ).fetchall()

    agg = {}
    for r in rows:
        sc = r["subject_code"]
        topic = (r["topic"] or "General").strip()
        key = (sc, topic)
        entry = agg.setdefault(key, {
            "subject_code": sc,
            "subject_short": SUBJECTS.get(sc, {}).get("short", sc),
            "topic": topic,
            "attempts": 0,
            "ratios": [],
        })
        entry["attempts"] += 1
        sc_str = (r["score_estimate"] or "").strip()
        if "/" in sc_str:
            try:
                num, den = sc_str.split("/", 1)
                entry["ratios"].append(float(num.strip()) / max(float(den.strip()), 1.0))
            except Exception:
                pass

    out = []
    for entry in agg.values():
        avg_pct = round(100 * sum(entry["ratios"]) / len(entry["ratios"]), 1) if entry["ratios"] else None
        status = "Weak — Revise Today" if (avg_pct is not None and avg_pct < 60) else ("Needs Polish" if (avg_pct is not None and avg_pct < 75) else "Strong / Pending")
        out.append({
            "subject_code": entry["subject_code"],
            "subject_short": entry["subject_short"],
            "topic": entry["topic"],
            "attempts": entry["attempts"],
            "avg_pct": avg_pct,
            "status": status,
        })
    out.sort(key=lambda x: (x["avg_pct"] if x["avg_pct"] is not None else 50.0))
    return out


def generate_last_week_plan(exam_date_str: str, hours_per_day: float = 8.0, subject_codes: list[str] | None = None) -> list[dict]:
    """Generate and persist a day-by-day revision plan leading up to exam_date."""
    try:
        exam_dt = datetime.strptime(exam_date_str, "%Y-%m-%d").date()
    except Exception:
        exam_dt = date(2026, 12, 21)

    today = date.today()
    days_left = max(3, min(14, (exam_dt - today).days))
    codes = subject_codes or ["531", "532", "533", "535", "536"]
    weak = get_weak_topics_summary()
    weak_str = ", ".join(f"{w['subject_short']}: {w['topic']}" for w in weak[:3]) or "Low-scoring practice topics"

    plan_items = []
    for d_offset in range(days_left):
        cur_dt = (today + timedelta(days=d_offset)).isoformat()
        progress = d_offset / max(days_left - 1, 1)
        subj_c = codes[d_offset % len(codes)]
        subj_s = SUBJECTS.get(subj_c, {}).get("short", subj_c)

        if progress < 0.30:
            phase = "Phase 1: Dec 2026 Amendments"
            tasks = [
                (f"Review Dec 2026 Amendment Supplement for {subj_c} ({subj_s}) + AI Revision Summary", round(hours_per_day * 0.5, 1)),
                (f"Practice 2 Amendment-driven Case Studies in {subj_s}", round(hours_per_day * 0.5, 1)),
            ]
        elif progress < 0.60:
            phase = "Phase 2: High-Weight PYQs"
            tasks = [
                (f"Solve 5-cycle Evergreen PYQs & compare with Official Guideline Answers ({subj_c} {subj_s})", round(hours_per_day * 0.6, 1)),
                (f"Drill Secretarial Standards / Drafting formats ({subj_s})", round(hours_per_day * 0.4, 1)),
            ]
        elif progress < 0.85:
            phase = "Phase 3: Timed 100-Mark Mocks"
            tasks = [
                (f"Take full 3-Hour 100-Mark Mock Paper for {subj_c} ({subj_s}) & submit for Rubric Grading", round(hours_per_day * 0.6, 1)),
                (f"Review Mock Score Report & missing statutory citations", round(hours_per_day * 0.4, 1)),
            ]
        else:
            phase = "Phase 4: Bookmarks & Weak Topics"
            tasks = [
                (f"Revise Bookmarked Questions & Last-Day Revision Pack ({subj_s})", round(hours_per_day * 0.5, 1)),
                (f"Target Weak Topics & SM-2 Flashcards ({weak_str})", round(hours_per_day * 0.5, 1)),
            ]

        for t_text, hrs in tasks:
            plan_items.append({
                "plan_date": cur_dt,
                "phase_label": phase,
                "subject_code": subj_c,
                "task_text": t_text,
                "hours": hrs,
            })

    with db_session() as conn:
        conn.execute("DELETE FROM study_plan_items")
        conn.executemany(
            """INSERT INTO study_plan_items (plan_date, phase_label, subject_code, task_text, hours, completed)
               VALUES (:plan_date, :phase_label, :subject_code, :task_text, :hours, 0)""",
            plan_items,
        )
        saved = [dict(r) for r in conn.execute("SELECT * FROM study_plan_items ORDER BY plan_date ASC, id ASC").fetchall()]
    return saved


def generate_flashcards_from_corpus(subject_code: str, limit: int = 12) -> list[dict]:
    """Auto-generate revision flashcards from Dec 2026 Amendments and Guideline Answers with citation status."""
    today_iso = date.today().isoformat()
    cards = []

    with db_session() as conn:
        amends = conn.execute(
            "SELECT id, source_file, page_num, title, content FROM knowledge_chunks WHERE doc_type='amendment' AND subject_code=? LIMIT ?",
            (subject_code, max(4, limit // 2)),
        ).fetchall()
        qs = conn.execute(
            "SELECT id, session, question_num, question_text, answer_text FROM questions WHERE subject_code=? AND LENGTH(TRIM(answer_text)) > 120 LIMIT ?",
            (subject_code, max(4, limit // 2)),
        ).fetchall()

        for a in amends:
            cits = extract_citations(a["content"])
            cit_hint = cits[0]["raw"] if cits else a["title"][:60]
            front = f"[{SUBJECTS.get(subject_code, {}).get('short', subject_code)} Dec '26 Amend] What changed regarding: {cit_hint}?"
            back = a["content"][:420].strip()
            ver = verify_citations(back, a["content"])
            status = "VERIFIED" if ver["summary"]["verified"] > 0 else "IN_CORPUS"
            cards.append((subject_code, front, back, f"{a['source_file']} p.{a['page_num']}", status, today_iso))

        for q in qs:
            cits = extract_citations(q["answer_text"])
            cit_hint = ", ".join(c["raw"] for c in cits[:2]) if cits else q["question_num"]
            front = f"[{SUBJECTS.get(subject_code, {}).get('short', subject_code)} {q['session']}] Key provision for {cit_hint}: {q['question_text'][:140].strip()}..."
            back = q["answer_text"][:450].strip()
            ver = verify_citations(back, q["answer_text"])
            status = "VERIFIED" if ver["summary"]["verified"] > 0 else "IN_CORPUS"
            cards.append((subject_code, front, back, f"{q['session']} {q['question_num']}", status, today_iso))

        conn.executemany(
            """INSERT INTO flashcards (subject_code, front, back, source_tag, citation_status, next_review_date)
               VALUES (?, ?, ?, ?, ?, ?)""",
            cards,
        )
        all_cards = [dict(r) for r in conn.execute("SELECT * FROM flashcards WHERE subject_code=? ORDER BY id DESC LIMIT 30", (subject_code,)).fetchall()]
    return all_cards


def review_flashcard_sm2(card_id: int, quality: int) -> dict | None:
    """Apply SM-2 spaced repetition algorithm (quality 0..5)."""
    q = max(0, min(5, int(quality)))
    with db_session() as conn:
        row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
        if not row:
            return None
        ef = float(row["ease_factor"] or 2.5)
        reps = int(row["repetitions"] or 0)
        interval = int(row["interval_days"] or 1)

        if q < 3:
            reps = 0
            interval = 1
        else:
            if reps == 0:
                interval = 1
            elif reps == 1:
                interval = 6
            else:
                interval = max(1, round(interval * ef))
            reps += 1

        ef = max(1.3, round(ef + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)), 2))
        next_dt = (date.today() + timedelta(days=interval)).isoformat()

        conn.execute(
            "UPDATE flashcards SET ease_factor=?, interval_days=?, repetitions=?, next_review_date=? WHERE id=?",
            (ef, interval, reps, next_dt, card_id),
        )
        updated = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    return dict(updated)


def export_flashcards_anki_csv(subject_code: str = "") -> str:
    """Export flashcards as Anki-compatible CSV (Front, Back, Tags)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Front", "Back", "Tags"])
    with db_session() as conn:
        if subject_code:
            rows = conn.execute("SELECT * FROM flashcards WHERE subject_code=? ORDER BY id DESC", (subject_code,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM flashcards ORDER BY subject_code, id DESC").fetchall()
    for r in rows:
        tag = f"CS_Prof_{r['subject_code']} {r['citation_status']}".strip()
        writer.writerow([r["front"], f"{r['back']}\n\n[Source: {r['source_tag']} | {r['citation_status']}]", tag])
    return buf.getvalue()


def find_linked_pyqs_for_amendment(subject_code: str, content: str, limit: int = 3) -> list[dict]:
    """Link an amendment chunk to past year questions testing the underlying provision."""
    cits = extract_citations(content)
    query = " ".join(c["raw"] for c in cits[:3]) if cits else content[:120]
    return search_questions(query=query, subject_code=subject_code, limit=limit)


def get_top_doubt_topics(limit: int = 8) -> list[dict]:
    """Aggregate chat_sessions by topic_tag & subject_code for the Doubt Log."""
    with db_session() as conn:
        rows = conn.execute(
            """SELECT COALESCE(NULLIF(topic_tag, ''), title) AS topic,
                      COALESCE(subject_code, 'All') AS subject_code,
                      COUNT(*) AS ask_count
               FROM chat_sessions
               GROUP BY topic, subject_code
               ORDER BY ask_count DESC, MAX(updated_at) DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
