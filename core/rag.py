import json
import re
from core.db import db_session


def _safe_fts_query(raw_query: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9]{2,}", raw_query or "")
    if not tokens:
        return ""
    # Use OR for broad recall, FTS5 bm25 ranks multi-hit matches highest
    unique = list(dict.fromkeys(tokens[:12]))
    return " OR ".join(f'"{t}"' for t in unique)


def search_questions(
    query: str = "",
    subject_code: str = "",
    session: str = "",
    q_type: str = "",
    limit: int = 30,
) -> list[dict]:
    fts_q = _safe_fts_query(query)
    where_clauses = []
    params = []

    if subject_code:
        where_clauses.append("q.subject_code = ?")
        params.append(subject_code)
    if session:
        where_clauses.append("q.session = ?")
        params.append(session)
    if q_type:
        where_clauses.append("q.question_type = ?")
        params.append(q_type)

    with db_session() as conn:
        if fts_q:
            where_clauses.append("questions_fts MATCH ?")
            params.append(fts_q)
            where_sql = " AND ".join(where_clauses)
            sql = f"""
                SELECT q.*, bm25(questions_fts) AS rank
                FROM questions_fts
                JOIN questions q ON q.id = questions_fts.rowid
                WHERE {where_sql}
                ORDER BY rank
                LIMIT ?
            """
            params.append(limit)
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT q.*
                FROM questions q
                {where_sql}
                ORDER BY q.year DESC, q.exam_month DESC, q.subject_code ASC, q.question_num ASC
                LIMIT ?
            """
            params.append(limit)

        rows = conn.execute(sql, params).fetchall()

    results = []
    for r in rows:
        d = dict(r)
        try:
            d["topics"] = json.loads(d.get("topics_json") or "[]")
        except Exception:
            d["topics"] = []
        results.append(d)
    return results


def search_knowledge(
    query: str,
    subject_code: str = "",
    doc_type: str = "",
    limit: int = 8,
) -> list[dict]:
    fts_q = _safe_fts_query(query)
    where_clauses = []
    params = []

    if subject_code:
        where_clauses.append("k.subject_code = ?")
        params.append(subject_code)
    if doc_type:
        where_clauses.append("k.doc_type = ?")
        params.append(doc_type)

    with db_session() as conn:
        if fts_q:
            where_clauses.append("chunks_fts MATCH ?")
            params.append(fts_q)
            where_sql = " AND ".join(where_clauses)
            sql = f"""
                SELECT k.*, bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN knowledge_chunks k ON k.id = chunks_fts.rowid
                WHERE {where_sql}
                ORDER BY rank
                LIMIT ?
            """
            params.append(limit)
        else:
            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
            sql = f"""
                SELECT k.*
                FROM knowledge_chunks k
                {where_sql}
                ORDER BY k.page_num ASC, k.chunk_index ASC
                LIMIT ?
            """
            params.append(limit)

        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def get_rag_context(subject_code: str, topic_or_query: str) -> dict:
    """Retrieve grounded context from Dec 2026 Amendments, ICSI Modules, and PYQs."""
    amendments = search_knowledge(topic_or_query, subject_code=subject_code, doc_type="amendment", limit=4)
    modules = search_knowledge(topic_or_query, subject_code=subject_code, doc_type="module", limit=4)
    pyqs = search_questions(query=topic_or_query, subject_code=subject_code, limit=4)

    # Fallback: if FTS didn't match specific query in amendments, still grab top amendments for subject
    if not amendments and subject_code:
        amendments = search_knowledge("", subject_code=subject_code, doc_type="amendment", limit=2)

    parts = []
    if amendments:
        parts.append("=== DECEMBER 2026 AMENDMENT SUPPLEMENTS ===")
        for a in amendments:
            parts.append(f"[{a['source_file']} | p.{a['page_num']}]\n{a['content'][:950]}")

    if modules:
        parts.append("\n=== ICSI STUDY MODULE EXCERPTS ===")
        for m in modules:
            parts.append(f"[{m['source_file']} | p.{m['page_num']}]\n{m['content'][:950]}")

    if pyqs:
        parts.append("\n=== PAST YEAR QUESTIONS & GUIDELINE ANSWERS ===")
        for q in pyqs:
            ans_preview = (q.get("answer_text") or "")[:700]
            parts.append(
                f"[{q['session']} | {q['question_num']} | {q['question_type']} | {q['marks']} marks]\n"
                f"Q: {q['question_text'][:800]}\nGuideline Answer Excerpt: {ans_preview}"
            )

    return {
        "amendments": amendments,
        "modules": modules,
        "pyqs": pyqs,
        "context_text": "\n\n".join(parts),
    }
