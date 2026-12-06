import json
import re
from config import SYNONYM_MAP
from core.db import db_session


def normalize_query(raw_query: str) -> str:
    """Normalize legal abbreviations and spacing in search queries without touching stored corpus."""
    q = (raw_query or "").strip()
    if not q:
        return ""
    q = re.sub(r"\b(?:Secs?\.?|S\.)\s*(\d+)", r"Section \1", q, flags=re.IGNORECASE)
    q = re.sub(r"\bRegs?\.?\s*(\d+)", r"Regulation \1", q, flags=re.IGNORECASE)
    return q


def _extract_tokens(raw_query: str) -> list[str]:
    norm = normalize_query(raw_query)
    # Keep hyphenated codes like MR-3, SS-1, MGT-7 intact as well as words
    tokens = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?", norm)
    return [t for t in tokens if len(t) >= 2]


def expand_query_terms(raw_query: str) -> tuple[str, str]:
    """
    Build (primary_fts_query, broad_fallback_fts_query) using SYNONYM_MAP.
    """
    tokens = _extract_tokens(raw_query)
    if not tokens:
        return "", ""

    expanded = []
    seen = set()
    for t in tokens[:10]:
        tl = t.lower()
        if tl not in seen:
            seen.add(tl)
            expanded.append(t)
        for syn in SYNONYM_MAP.get(tl, []):
            for st in _extract_tokens(syn):
                stl = st.lower()
                if stl not in seen:
                    seen.add(stl)
                    expanded.append(st)

    # Primary: original tokens + synonyms with OR (FTS5 bm25 ranks multi-hit matches highest)
    primary = " OR ".join(f'"{t}"' for t in expanded[:18])
    # Broad fallback: shorter subset of highest-signal tokens
    broad_tokens = [t for t in expanded if len(t) >= 3][:8] or expanded[:8]
    broad = " OR ".join(f'"{t}"' for t in broad_tokens)
    return primary, broad


def _safe_fts_query(raw_query: str) -> str:
    primary, _ = expand_query_terms(raw_query)
    return primary


def search_questions(
    query: str = "",
    subject_code: str = "",
    session: str = "",
    q_type: str = "",
    limit: int = 30,
    min_results: int = 3,
) -> list[dict]:
    primary_q, broad_q = expand_query_terms(query)
    base_where = []
    base_params = []

    if subject_code:
        base_where.append("q.subject_code = ?")
        base_params.append(subject_code)
    if session:
        base_where.append("q.session = ?")
        base_params.append(session)
    if q_type:
        base_where.append("q.question_type = ?")
        base_params.append(q_type)

    with db_session() as conn:
        rows = []
        if primary_q:
            where_sql = " AND ".join(base_where + ["questions_fts MATCH ?"])
            sql = f"""
                SELECT q.*, bm25(questions_fts) AS rank
                FROM questions_fts
                JOIN questions q ON q.id = questions_fts.rowid
                WHERE {where_sql}
                ORDER BY rank
                LIMIT ?
            """
            rows = conn.execute(sql, base_params + [primary_q, limit]).fetchall()

            # Broader fallback if too few results
            if len(rows) < min_results and broad_q and broad_q != primary_q:
                rows_b = conn.execute(sql, base_params + [broad_q, limit]).fetchall()
                seen_ids = {r["id"] for r in rows}
                for rb in rows_b:
                    if rb["id"] not in seen_ids:
                        rows.append(rb)
                        seen_ids.add(rb["id"])
        else:
            where_sql = ("WHERE " + " AND ".join(base_where)) if base_where else ""
            sql = f"""
                SELECT q.*
                FROM questions q
                {where_sql}
                ORDER BY q.year DESC, q.exam_month DESC, q.subject_code ASC, q.question_num ASC
                LIMIT ?
            """
            rows = conn.execute(sql, base_params + [limit]).fetchall()

    results = []
    for r in rows[:limit]:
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
    min_results: int = 3,
) -> list[dict]:
    primary_q, broad_q = expand_query_terms(query)
    base_where = []
    base_params = []

    if subject_code:
        base_where.append("k.subject_code = ?")
        base_params.append(subject_code)
    if doc_type:
        base_where.append("k.doc_type = ?")
        base_params.append(doc_type)

    with db_session() as conn:
        rows = []
        if primary_q:
            where_sql = " AND ".join(base_where + ["chunks_fts MATCH ?"])
            sql = f"""
                SELECT k.*, bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN knowledge_chunks k ON k.id = chunks_fts.rowid
                WHERE {where_sql}
                ORDER BY rank
                LIMIT ?
            """
            rows = conn.execute(sql, base_params + [primary_q, limit]).fetchall()

            if len(rows) < min_results and broad_q and broad_q != primary_q:
                rows_b = conn.execute(sql, base_params + [broad_q, limit]).fetchall()
                seen_ids = {r["id"] for r in rows}
                for rb in rows_b:
                    if rb["id"] not in seen_ids:
                        rows.append(rb)
                        seen_ids.add(rb["id"])
        else:
            where_sql = ("WHERE " + " AND ".join(base_where)) if base_where else ""
            sql = f"""
                SELECT k.*
                FROM knowledge_chunks k
                {where_sql}
                ORDER BY k.page_num ASC, k.chunk_index ASC
                LIMIT ?
            """
            rows = conn.execute(sql, base_params + [limit]).fetchall()

    return [dict(r) for r in rows[:limit]]


def get_chunk_by_id(chunk_id: int) -> dict | None:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM knowledge_chunks WHERE id = ?", (chunk_id,)).fetchone()
    return dict(row) if row else None


def get_rag_context(subject_code: str, topic_or_query: str) -> dict:
    """Retrieve grounded context from Dec 2026 Amendments, ICSI Modules, and PYQs."""
    amendments = search_knowledge(topic_or_query, subject_code=subject_code, doc_type="amendment", limit=4)
    modules = search_knowledge(topic_or_query, subject_code=subject_code, doc_type="module", limit=4)
    pyqs = search_questions(query=topic_or_query, subject_code=subject_code, limit=4)

    if not amendments and subject_code:
        amendments = search_knowledge("", subject_code=subject_code, doc_type="amendment", limit=2)

    # Check total module grounding for this subject in DB
    with db_session() as conn:
        total_mod = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE doc_type='module' AND subject_code=?",
            (subject_code,),
        ).fetchone()[0]

    limited_grounding = (total_mod < 5) or (len(modules) + len(amendments) < 2)

    parts = []
    sources = []

    if amendments:
        parts.append("=== DECEMBER 2026 AMENDMENT SUPPLEMENTS ===")
        for a in amendments:
            parts.append(f"[{a['source_file']} | p.{a['page_num']}]\n{a['content'][:950]}")
            sources.append({
                "doc_type": "amendment",
                "subject_code": a["subject_code"],
                "source_file": a["source_file"],
                "page_num": a["page_num"],
                "chunk_id": a["id"],
                "snippet": a["content"][:180].replace("\n", " "),
            })

    if modules:
        parts.append("\n=== ICSI STUDY MODULE EXCERPTS ===")
        for m in modules:
            parts.append(f"[{m['source_file']} | p.{m['page_num']}]\n{m['content'][:950]}")
            sources.append({
                "doc_type": "module",
                "subject_code": m["subject_code"],
                "source_file": m["source_file"],
                "page_num": m["page_num"],
                "chunk_id": m["id"],
                "snippet": m["content"][:180].replace("\n", " "),
            })

    if pyqs:
        parts.append("\n=== PAST YEAR QUESTIONS & GUIDELINE ANSWERS ===")
        for q in pyqs:
            ans_preview = (q.get("answer_text") or "")[:700]
            parts.append(
                f"[{q['session']} | {q['question_num']} | {q['question_type']} | {q['marks']} marks]\n"
                f"Q: {q['question_text'][:800]}\nGuideline Answer Excerpt: {ans_preview}"
            )
            sources.append({
                "doc_type": "pyq",
                "subject_code": q["subject_code"],
                "session": q["session"],
                "question_num": q["question_num"],
                "question_id": q["id"],
                "snippet": q["question_text"][:180].replace("\n", " "),
            })

    return {
        "amendments": amendments,
        "modules": modules,
        "pyqs": pyqs,
        "sources": sources,
        "limited_grounding": limited_grounding,
        "total_module_chunks": total_mod,
        "context_text": "\n\n".join(parts),
    }
