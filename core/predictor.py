import json
from collections import defaultdict
from config import SUBJECTS, EXAM_SESSIONS_ORDER
from core.db import db_session
from core.rag import search_knowledge

SESSION_WEIGHTS = {
    "June 2024": 0.65,
    "December 2024": 0.85,
    "June 2025": 1.05,
    "December 2025": 1.25,
    "June 2026": 1.45,
}


def analyze_subject_trends(subject_code: str) -> dict:
    """Analyze 5-cycle PYQ history + Dec 2026 Amendments to predict Dec 2026 exam topics."""
    subj = SUBJECTS.get(subject_code)
    if not subj:
        return {}

    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM questions WHERE subject_code = ? ORDER BY year ASC, exam_month DESC",
            (subject_code,),
        ).fetchall()
        amendment_count = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE doc_type='amendment' AND subject_code=?",
            (subject_code,),
        ).fetchone()[0]
        practice_rows = conn.execute(
            "SELECT topic, score_estimate FROM practice_history WHERE subject_code = ?",
            (subject_code,),
        ).fetchall()

    questions = [dict(r) for r in rows]

    # Map practiced topics & average score ratio (0.0 to 1.0)
    practiced_topics = defaultdict(list)
    for pr in practice_rows:
        t = (pr["topic"] or "").strip()
        sc = (pr["score_estimate"] or "").strip()
        if t and "/" in sc:
            try:
                num, den = sc.split("/", 1)
                ratio = float(num.strip()) / max(float(den.strip()), 1.0)
                practiced_topics[t.lower()].append(min(1.0, max(0.0, ratio)))
            except Exception:
                pass

    # 1. Question-type distribution overall & by session
    type_counts = defaultdict(int)
    session_type_matrix = {s: defaultdict(int) for s in EXAM_SESSIONS_ORDER}
    session_counts = defaultdict(int)

    for q in questions:
        qt = q.get("question_type") or "Analytical / Compliance"
        sess = q.get("session") or ""
        type_counts[qt] += 1
        session_counts[sess] += 1
        if sess in session_type_matrix:
            session_type_matrix[sess][qt] += 1

    # 2. Topic frequency, recency, due-cycle gap, and Dec 2026 amendment boost
    topic_stats = {}
    for topic in subj["key_topics"]:
        topic_stats[topic] = {
            "topic": topic,
            "appearances": 0,
            "sessions": [],
            "weighted_score": 0.0,
            "in_june_2026": False,
            "in_amendment": False,
            "amendment_hits": 0,
            "dominant_type": "Case Study",
            "type_votes": defaultdict(int),
        }

    for q in questions:
        try:
            q_topics = json.loads(q.get("topics_json") or "[]")
        except Exception:
            q_topics = []
        sess = q.get("session") or ""
        w = SESSION_WEIGHTS.get(sess, 1.0)
        marks_factor = min(2.0, max(0.8, (q.get("marks") or 5) / 10.0))
        qt = q.get("question_type") or "Analytical / Compliance"
        for t in q_topics:
            if t in topic_stats:
                ts = topic_stats[t]
                ts["appearances"] += 1
                if sess not in ts["sessions"]:
                    ts["sessions"].append(sess)
                ts["weighted_score"] += w * marks_factor
                ts["type_votes"][qt] += 1
                if sess == "June 2026":
                    ts["in_june_2026"] = True

    # Cross-reference Dec 2026 Amendment Supplements
    for topic, ts in topic_stats.items():
        if amendment_count > 0:
            hits = search_knowledge(topic, subject_code=subject_code, doc_type="amendment", limit=3)
            if hits:
                ts["in_amendment"] = True
                ts["amendment_hits"] = len(hits)
                ts["weighted_score"] += 1.85  # Strong ICSI amendment signal

        # Due-cycle bonus: appeared in 2024/2025 but skipped in June 2026
        if ts["appearances"] >= 1 and not ts["in_june_2026"]:
            ts["weighted_score"] += 0.9

        if ts["type_votes"]:
            ts["dominant_type"] = max(ts["type_votes"].items(), key=lambda x: x[1])[0]

    # Normalize scores to 45% - 96% probability range
    max_score = max((ts["weighted_score"] for ts in topic_stats.values()), default=1.0) or 1.0
    predictions = []
    for ts in topic_stats.values():
        norm = ts["weighted_score"] / max_score
        prob = int(round(42 + norm * 54))
        prob = max(35, min(96, prob))

        if prob >= 80:
            tier = "Must-Prepare"
        elif prob >= 64:
            tier = "High Probability"
        else:
            tier = "Moderate"

        reasons = []
        if ts["in_amendment"]:
            reasons.append("Updated in Dec 2026 Amendment Supplement")
        if ts["appearances"] >= 3:
            reasons.append(f"Core pillar (asked in {ts['appearances']} past papers)")
        elif ts["appearances"] >= 1 and not ts["in_june_2026"]:
            reasons.append("Due for rotation (skipped in June 2026)")
        elif ts["in_june_2026"]:
            reasons.append("Recently tested in June 2026")
        if not reasons:
            reasons.append("Syllabus core topic")

        # Compute Study ROI based on practice_history
        scores_list = practiced_topics.get(ts["topic"].lower(), [])
        if scores_list:
            avg_score = sum(scores_list) / len(scores_list)
            roi_label = "Revise Now" if (prob >= 75 and avg_score < 0.65) else ("Strong" if avg_score >= 0.75 else "Moderate")
            practice_status = f"{int(round(avg_score * 100))}% avg ({len(scores_list)}x)"
        else:
            roi_label = "High ROI (Unpracticed)" if prob >= 75 else "Pending"
            practice_status = "Not practiced yet"

        predictions.append({
            "topic": ts["topic"],
            "probability": prob,
            "tier": tier,
            "appearances": ts["appearances"],
            "sessions": ts["sessions"],
            "in_amendment": ts["in_amendment"],
            "dominant_type": ts["dominant_type"],
            "rationale": " • ".join(reasons),
            "roi_label": roi_label,
            "practice_status": practice_status,
        })

    predictions.sort(key=lambda x: x["probability"], reverse=True)

    return {
        "subject": subj,
        "total_questions_analyzed": len(questions),
        "amendment_chunks_count": amendment_count,
        "type_counts": dict(type_counts),
        "session_counts": dict(session_counts),
        "session_type_matrix": {s: dict(v) for s, v in session_type_matrix.items()},
        "predictions": predictions,
    }
