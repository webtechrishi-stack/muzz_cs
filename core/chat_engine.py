import hashlib
import json
import logging
import os
import re
import time
from datetime import date, datetime
from google import genai
from config import SUBJECTS, MENTOR_PERSONA_PROMPT, CHAT_MODES
from core.ai_engine import get_api_key
from core.citation_check import verify_citations, extract_citations
from core.db import db_session
from core.rag import normalize_query, search_knowledge, search_questions, get_chunk_by_id
from core.study_tools import get_weak_topics_summary

logger = logging.getLogger("cs_prof_ai.chat")

MAX_CHAT_CONTEXT_CHARS = 9500
MAX_MESSAGE_CHARS = 4000

INTENT_LEGAL = {
    "concept_explanation",
    "case_study_solving",
    "drafting_help",
    "section_form_lookup",
    "amendment_query",
    "answer_review",
}


def classify_intent(message: str, mode: str = "Explain") -> str:
    """Classify student message into one of the 10 CS Mentor intents."""
    low = (message or "").lower().strip()
    m_low = (mode or "").lower()

    # Off-topic detection (clear non-study topics)
    off_topic_kw = [
        "recipe", "cricket score", "ipl", "movie", "song lyrics", "weather",
        "astrology", "bitcoin price", "stock tip", "write a poem", "joke",
    ]
    if any(k in low for k in off_topic_kw) and not any(
        cs in low for cs in ["company", "section", "sebi", "icsi", "audit", "law", "tax", "esg", "ibc"]
    ):
        return "off_topic"

    # Cheating / leaked paper guardrail
    if any(k in low for k in ["leaked paper", "leak paper", "question paper leak", "cheat in exam", "hack icsi", "buy paper"]):
        return "cheating_refusal"

    # Exam-stress / empathy guardrail
    if any(k in low for k in ["so stressed", "too stressed", "panicking", "panic", "overwhelmed", "scared of exam", "giving up", "anxious about exam", "can't remember anything"]):
        return "exam_stress"

    if "review" in m_low or any(k in low for k in ["review my answer", "grade my answer", "check my answer", "evaluate my answer"]):
        return "answer_review"

    if any(k in low for k in ["ca vs cs", "ca-to-cs", "ca to cs", "difference between ca", "statutory audit and secretarial", "ca student"]):
        return "ca_vs_cs_comparison"

    if any(k in low for k in ["study plan", "revision plan", "schedule", "days left", "timetable", "last week"]):
        return "study_planning"

    if "strategy" in m_low or any(k in low for k in ["exam strategy", "time management", "manage time", "3 hours", "pacing", "checklist", "how to attempt", "how many marks", "selection of question", "stressed", "anxious"]):
        return "exam_strategy"

    if "amend" in m_low or any(k in low for k in ["amendment", "supplement", "may 2026", "december 2026 update", "what changed", "recent change"]):
        return "amendment_query"

    if "draft" in m_low or any(k in low for k in ["draft ", "deed", "specimen", "resolution", "notice of board", "plaint", "affidavit", "petition"]):
        return "drafting_help"

    if "case" in m_low or any(k in low for k in ["case study", "ltd.", "limited", "facts:", "in the instant case", "advise the board"]):
        return "case_study_solving"

    if any(k in low for k in ["section ", "sec.", "s.", "form ", "mr-3", "mgt-7", "aoc-4", "dir-12", "regulation ", "ss-1", "ss-2", "penalty", "time limit"]):
        return "section_form_lookup"

    return "concept_explanation"


def rewrite_standalone_query(message: str, history: list[dict]) -> str:
    """
    Rewrite follow-up questions (e.g., 'what about its penalty?') into a standalone
    retrieval query using the last 2-3 turns, then apply synonym normalization.
    """
    msg = (message or "").strip()
    low = msg.lower()
    is_followup = (
        len(msg.split()) <= 7
        or any(p in low for p in ["its ", "this ", "that ", "same ", "above ", "penalty", "what about", "how to write", "example", "time limit"])
    )

    context_hints = []
    if is_followup and history:
        recent = [h for h in history[-4:] if h.get("role") == "user"]
        for h in recent[-2:]:
            txt = (h.get("content") or "")[:200]
            cits = [c["raw"] for c in extract_citations(txt)]
            if cits:
                context_hints.extend(cits[:3])
            else:
                words = [w for w in re.findall(r"[A-Za-z0-9-]{4,}", txt)][:5]
                context_hints.extend(words)

    combined = f"{msg} {' '.join(dict.fromkeys(context_hints))}".strip()
    return normalize_query(combined)


def _resolve_attached_context(attached_context: dict | None) -> tuple[str, list[dict]]:
    """Load attached PYQ or knowledge chunk if provided by UI."""
    if not attached_context or not isinstance(attached_context, dict):
        return "", []

    atype = attached_context.get("type", "")
    aid = attached_context.get("id")
    raw_text = (attached_context.get("text") or "").strip()
    sources = []

    if atype == "pyq" and aid:
        with db_session() as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (int(aid),)).fetchone()
        if row:
            q = dict(row)
            txt = f"[ATTACHED PYQ: {q['subject_code']} {q['session']} {q['question_num']}]\nQuestion: {q['question_text'][:1400]}"
            if q.get("answer_text"):
                txt += f"\nOfficial Guideline Answer: {q['answer_text'][:1400]}"
            sources.append({
                "doc_type": "pyq",
                "subject_code": q["subject_code"],
                "session": q["session"],
                "question_num": q["question_num"],
                "question_id": q["id"],
                "snippet": q["question_text"][:180].replace("\n", " "),
            })
            return txt, sources

    if atype == "chunk" and aid:
        c = get_chunk_by_id(int(aid))
        if c:
            txt = f"[ATTACHED {c['doc_type'].upper()}: {c['source_file']} p.{c['page_num']}]\n{c['content'][:1600]}"
            sources.append({
                "doc_type": c["doc_type"],
                "subject_code": c["subject_code"],
                "source_file": c["source_file"],
                "page_num": c["page_num"],
                "chunk_id": c["id"],
                "snippet": c["content"][:180].replace("\n", " "),
            })
            return txt, sources

    if raw_text:
        return f"[ATTACHED CONTEXT]\n{raw_text[:1800]}", []

    return "", []


def retrieve_chat_context(
    standalone_query: str,
    subject_code: str | None,
    intent: str,
    attached_context: dict | None = None,
) -> dict:
    """Retrieve, prioritize, deduplicate, and cap context from core/rag.py."""
    sc = subject_code if (subject_code and subject_code in SUBJECTS) else ""
    attached_txt, attached_sources = _resolve_attached_context(attached_context)

    if intent in ("off_topic", "cheating_refusal", "exam_stress"):
        return {"context_text": "", "sources": [], "limited_grounding": False}

    # Retrieve curated exam-strategy content from DB for strategy questions (Phase 4)
    if intent == "exam_strategy":
        with db_session() as conn:
            s_rows = [dict(r) for r in conn.execute("SELECT * FROM exam_strategy_docs ORDER BY id ASC").fetchall()]
        if s_rows:
            s_blocks = [f"[CURATED ICSI EXAM STRATEGY: {r['title']}]\n{r['content']}" for r in s_rows]
            s_sources = [{"doc_type": "strategy", "title": r["title"], "snippet": r["content"][:160]} for r in s_rows]
            return {
                "context_text": "\n\n".join(s_blocks),
                "sources": s_sources,
                "limited_grounding": False,
            }

    # Prioritize amendments for law-change queries, guideline answers for exam-writing queries
    amend_limit = 5 if intent == "amendment_query" else 3
    mod_limit = 3 if intent == "amendment_query" else 4
    pyq_limit = 5 if intent in ("case_study_solving", "concept_explanation", "drafting_help") else 3

    amendments = search_knowledge(standalone_query, subject_code=sc, doc_type="amendment", limit=amend_limit)
    modules = search_knowledge(standalone_query, subject_code=sc, doc_type="module", limit=mod_limit)
    pyqs = search_questions(query=standalone_query, subject_code=sc, limit=pyq_limit)

    # For "how to write" / case-study queries, prefer PYQs that have official Guideline Answers
    pyqs.sort(key=lambda q: 0 if len((q.get("answer_text") or "").strip()) > 30 else 1)

    seen_chunks = set()
    seen_qs = set()
    sources = list(attached_sources)
    blocks = [attached_txt] if attached_txt else []

    for a in amendments:
        if a["id"] in seen_chunks:
            continue
        seen_chunks.add(a["id"])
        blocks.append(f"[DEC 2026 AMENDMENT | {a['source_file']} p.{a['page_num']}]\n{a['content'][:950]}")
        sources.append({
            "doc_type": "amendment",
            "subject_code": a["subject_code"],
            "source_file": a["source_file"],
            "page_num": a["page_num"],
            "chunk_id": a["id"],
            "snippet": a["content"][:180].replace("\n", " "),
        })

    for m in modules:
        if m["id"] in seen_chunks:
            continue
        seen_chunks.add(m["id"])
        blocks.append(f"[ICSI MODULE | {m['source_file']} p.{m['page_num']}]\n{m['content'][:950]}")
        sources.append({
            "doc_type": "module",
            "subject_code": m["subject_code"],
            "source_file": m["source_file"],
            "page_num": m["page_num"],
            "chunk_id": m["id"],
            "snippet": m["content"][:180].replace("\n", " "),
        })

    for q in pyqs:
        if q["id"] in seen_qs:
            continue
        seen_qs.add(q["id"])
        ans = (q.get("answer_text") or "").strip()
        ans_block = f"\nOfficial Guideline Answer: {ans[:850]}" if ans else "\n(No official guideline answer in corpus)"
        blocks.append(
            f"[PYQ | {q['subject_code']} {q['session']} {q['question_num']} | {q['marks']}m | {q['question_type']}]\n"
            f"Q: {q['question_text'][:750]}{ans_block}"
        )
        sources.append({
            "doc_type": "pyq",
            "subject_code": q["subject_code"],
            "session": q["session"],
            "question_num": q["question_num"],
            "question_id": q["id"],
            "snippet": q["question_text"][:180].replace("\n", " "),
        })

    # Cap total context size cleanly
    context_text = ""
    for b in blocks:
        if len(context_text) + len(b) + 2 > MAX_CHAT_CONTEXT_CHARS:
            remaining = MAX_CHAT_CONTEXT_CHARS - len(context_text) - 2
            if remaining > 200:
                context_text += "\n\n" + b[:remaining]
            break
        context_text = f"{context_text}\n\n{b}".strip()

    limited_grounding = len(modules) + len(amendments) == 0 and len(pyqs) == 0
    if sc and not limited_grounding:
        with db_session() as conn:
            mod_cnt = conn.execute(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE doc_type='module' AND subject_code=?",
                (sc,),
            ).fetchone()[0]
        if mod_cnt < 5 and len(amendments) == 0:
            limited_grounding = True

    return {
        "context_text": context_text,
        "sources": sources,
        "limited_grounding": limited_grounding,
    }


def get_student_context(subject_code: str | None = None) -> str:
    """Build student-aware context from practice_history weak topics and exam date."""
    weak = get_weak_topics_summary()
    if subject_code and subject_code in SUBJECTS:
        subj_weak = [w for w in weak if w["subject_code"] == subject_code]
        weak = subj_weak or weak

    weak_lines = [
        f"- {w['subject_short']} ({w['subject_code']}): {w['topic']} — {w['avg_pct']}% avg ({w['status']})"
        for w in weak[:4]
    ]

    exam_dt = date(2026, 12, 21)
    days_left = (exam_dt - date.today()).days

    parts = [f"Student: Muskan (CA student appearing for CS Professional Syllabus 2022, Dec 2026; ~{max(0, days_left)} days to exam)."]
    if weak_lines:
        parts.append("Recent Weak/Practiced Topics from practice_history:\n" + "\n".join(weak_lines))
    else:
        parts.append("No practice_history scores recorded yet.")
    return "\n".join(parts)


def _format_history(history: list[dict]) -> str:
    """Keep last 8 turns verbatim; summarize older turns concisely."""
    if not history:
        return "No prior conversation in this session."
    older = history[:-8]
    recent = history[-8:]
    parts = []
    if older:
        topics = [h["content"][:80].replace("\n", " ") for h in older if h["role"] == "user"]
        parts.append("EARLIER TURNS SUMMARY: Student previously asked about: " + " | ".join(topics[:5]))
    for h in recent:
        role = "Student" if h["role"] == "user" else "CS Mentor"
        parts.append(f"{role}: {h['content'][:1200]}")
    return "\n".join(parts)


def build_mentor_prompt(
    user_message: str,
    subject_code: str | None,
    mode: str,
    intent: str,
    retrieved: dict,
    student_ctx: str,
    history: list[dict],
) -> str:
    subj_label = SUBJECTS[subject_code]["name"] if (subject_code and subject_code in SUBJECTS) else "All CS Professional Subjects"
    mode_instr = CHAT_MODES.get(mode, CHAT_MODES["Explain"])

    grounding_notice = ""
    if not retrieved.get("context_text"):
        grounding_notice = (
            "CRITICAL: No matching ICSI material was retrieved for this query. "
            "State clearly: 'This is not covered in your loaded ICSI material - please verify in the study module' "
            "and provide only general guidance clearly labelled as unverified."
        )
    elif retrieved.get("limited_grounding"):
        grounding_notice = (
            "NOTE: Local module grounding for this paper is limited. Do NOT invent section numbers; "
            "if a detail is missing from the context below, state plainly that it is not covered in the loaded material."
        )

    return f"""{MENTOR_PERSONA_PROMPT}

ACTIVE SUBJECT: {subj_label}
ACTIVE MODE: {mode} — {mode_instr}
DETECTED INTENT: {intent}
{grounding_notice}

FORMATTING GUIDELINES (for clean UI callouts):
- Start long replies with `> **Quick Answer:** ...` followed by detailed sections.
- When highlighting key takeaways, use these exact blockquote prefixes where helpful:
  - `> **Exam Tip:** ...`
  - `> **Common Mistake:** ...`
  - `> **CA vs CS:** ...`
  - `> **Amendment Alert:** ...`
- End with 2-3 short suggested follow-up questions under `**Suggested Follow-ups:**`.

STUDENT CONTEXT:
{student_ctx}

RETRIEVED ICSI GROUNDED CONTEXT:
{retrieved.get('context_text') or '(None retrieved)'}

CONVERSATION HISTORY:
{_format_history(history)}

CURRENT STUDENT MESSAGE:
{user_message}"""


def stream_chat_reply(
    session_id: int,
    user_message: str,
    subject_code: str | None = None,
    mode: str = "Explain",
    attached_context: dict | None = None,
    regenerate: bool = False,
):
    """
    Generator yielding SSE-ready event dicts:
      - {"type": "meta", "intent": ..., "sources": ..., "limited_grounding": ...}
      - {"type": "delta", "text": ...}
      - {"type": "done", "content": ..., "citation_report": ..., "sources": ...}
    """
    with db_session() as conn:
        history = [
            dict(r)
            for r in conn.execute(
                "SELECT role, content FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
        ]

    intent = classify_intent(user_message, mode)
    standalone_q = rewrite_standalone_query(user_message, history)
    retrieved = retrieve_chat_context(standalone_q, subject_code, intent, attached_context)
    student_ctx = get_student_context(subject_code)

    yield {
        "type": "meta",
        "intent": intent,
        "standalone_query": standalone_q,
        "sources": retrieved["sources"],
        "limited_grounding": retrieved["limited_grounding"],
    }

    # Guardrails: off-topic, cheating refusal, exam-stress empathy (Phase 4)
    if intent in ("off_topic", "cheating_refusal", "exam_stress"):
        if intent == "cheating_refusal":
            reply = (
                "> **Policy Notice:** I cannot assist with leaked papers, cheating, or bypassing exam rules.\n\n"
                "Let's focus on legitimate high-yield preparation instead—pick a subject and we'll drill its **Evergreen PYQs** and **Dec 2026 Amendments** together."
            )
        elif intent == "exam_stress":
            reply = (
                "> **Take a Deep Breath, Muskan 😊:** Feeling overwhelmed right before exams is completely normal—you've already cleared tough CA stages, so you have the analytical foundation.\n\n"
                "Here is a gentle reset:\n"
                "1. Step away for a **10-minute water & stretch break**.\n"
                "2. When you're back, pick just **one small 5-mark topic** or **3 flashcards**—small wins rebuild momentum.\n"
                "3. Remember: examiners reward clear structure (*Facts → Issue → Law → Application → Conclusion*), not memorizing every word.\n\n"
                "Whenever you're ready, tell me one small topic we can revise calmly together! 💪"
            )
        else:
            reply = (
                "> **Quick Answer:** I'm your **CS Mentor** for the ICSI CS Professional (December 2026) exams, "
                "so I can only help with CS syllabus topics, case studies, drafting, amendments, and exam strategy.\n\n"
                "Tell me which paper (`531 ESG`, `532 DPA`, `533 CMADD`, `535 SMCF`, `536 CRVI`, or your Elective) "
                "you'd like to revise next! 😊"
            )
        yield {"type": "delta", "text": reply}
        yield {
            "type": "done",
            "content": reply,
            "sources": [],
            "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
        }
        return

    api_key = get_api_key()
    if not api_key:
        msg = (
            "> **Setup Required:** `GEMINI_API_KEY` is not configured in `.env`.\n\n"
            "Click **Configure Gemini Key** in the bottom-left sidebar (or add `GEMINI_API_KEY=...` to `.env`) "
            "to chat with CS Mentor. Meanwhile, all **PYQs, Guideline Answers, Amendments, and Stats** continue working offline!"
        )
        yield {"type": "delta", "text": msg}
        yield {
            "type": "done",
            "content": msg,
            "sources": retrieved["sources"],
            "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
        }
        return

    prompt = build_mentor_prompt(user_message, subject_code, mode, intent, retrieved, student_ctx, history)
    temperature = 0.25 if intent in INTENT_LEGAL else 0.45
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if model == "gemini-2.5-flash":
        model = "gemini-3.5-flash-lite"
    cache_key = hashlib.sha256(f"chat|{model}|{prompt}".encode("utf-8")).hexdigest()

    full_reply = ""
    served_from_cache = False

    if not regenerate:
        try:
            with db_session() as conn:
                row = conn.execute("SELECT response_text FROM ai_cache WHERE cache_key = ?", (cache_key,)).fetchone()
                if row:
                    full_reply = row["response_text"]
                    served_from_cache = True
                    yield {"type": "delta", "text": full_reply}
        except Exception:
            pass

    if not served_from_cache:
        last_err = ""
        for attempt, delay in enumerate((0, 1, 2, 4)):
            if delay:
                time.sleep(delay)
            try:
                client = genai.Client(api_key=api_key, http_options={"timeout": 45000})
                chunks_acc = []
                for chunk in client.models.generate_content_stream(
                    model=model,
                    contents=prompt,
                    config={"temperature": temperature},
                ):
                    delta = chunk.text or ""
                    if delta:
                        chunks_acc.append(delta)
                        yield {"type": "delta", "text": delta}
                full_reply = "".join(chunks_acc).strip()
                try:
                    with db_session() as conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO ai_cache (cache_key, model, response_text) VALUES (?, ?, ?)",
                            (cache_key, model, full_reply),
                        )
                except Exception:
                    pass
                break
            except Exception as e:
                last_err = str(e)
                logger.warning("Chat Gemini stream attempt %d failed: %s", attempt + 1, last_err)
                if not any(c in last_err for c in ("429", "500", "502", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE")):
                    break
        else:
            full_reply = ""

        if not full_reply and last_err:
            err_msg = (
                "> **Temporary AI Limit:** Gemini rate limit reached (429). Please wait a few seconds and retry."
                if ("429" in last_err or "RESOURCE_EXHAUSTED" in last_err)
                else f"> **AI Service Notice:** Could not reach Gemini right now ({last_err[:150]}). Please try again."
            )
            yield {"type": "delta", "text": err_msg}
            yield {
                "type": "done",
                "content": err_msg,
                "sources": retrieved["sources"],
                "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
            }
            return

    # Step 7: Verify citations against retrieved context & corpus whitelist
    cit_report = verify_citations(full_reply, retrieved.get("context_text", ""))
    if cit_report["summary"]["unverified"] > 0:
        warn_suffix = "\n\n> ⚠️ **Verification Note:** Some references above are not found in your ICSI material - verify before memorising."
        full_reply += warn_suffix
        yield {"type": "delta", "text": warn_suffix}

    yield {
        "type": "done",
        "content": full_reply,
        "sources": retrieved["sources"],
        "citation_report": cit_report,
    }
