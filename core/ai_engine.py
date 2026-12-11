import hashlib
import json
import logging
import os
import time
from google import genai
from google.genai import types
from config import SUBJECTS, ENV_PATH, PAPER_STRUCTURES
from core.citation_check import verify_citations
from core.db import db_session
from core.rubric import derive_or_load_rubric, grade_against_rubric

logger = logging.getLogger("cs_prof_ai")


def get_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key == "your_gemini_api_key_here":
        return ""
    return key


def save_api_key(new_key: str, model_name: str = "gemini-2.5-flash"):
    new_key = new_key.strip()
    os.environ["GEMINI_API_KEY"] = new_key
    if model_name:
        os.environ["GEMINI_MODEL"] = model_name.strip()

    lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            lines = f.readlines()

    updated = {"GEMINI_API_KEY": False, "GEMINI_MODEL": False}
    out = []
    for line in lines:
        if line.startswith("GEMINI_API_KEY="):
            out.append(f"GEMINI_API_KEY={new_key}\n")
            updated["GEMINI_API_KEY"] = True
        elif line.startswith("GEMINI_MODEL=") and model_name:
            out.append(f"GEMINI_MODEL={model_name.strip()}\n")
            updated["GEMINI_MODEL"] = True
        else:
            out.append(line)

    if not updated["GEMINI_API_KEY"]:
        out.append(f"GEMINI_API_KEY={new_key}\n")
    if not updated["GEMINI_MODEL"] and model_name:
        out.append(f"GEMINI_MODEL={model_name.strip()}\n")

    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(out)


def _call_gemini(
    prompt: str,
    temperature: float = 0.4,
    model_override: str = "",
    bypass_cache: bool = False,
) -> tuple[bool, str]:
    api_key = get_api_key()
    if not api_key:
        return False, "GEMINI_API_KEY is not configured."

    model = model_override or os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if model == "gemini-2.5-flash":
        model = "gemini-3.5-flash-lite"
    cache_key = hashlib.sha256(f"{model}|{prompt}".encode("utf-8")).hexdigest()

    if not bypass_cache:
        try:
            with db_session() as conn:
                row = conn.execute("SELECT response_text FROM ai_cache WHERE cache_key = ?", (cache_key,)).fetchone()
                if row:
                    return True, row["response_text"]
        except Exception:
            pass

    last_err = ""
    for attempt, delay in enumerate((0, 1, 2, 4)):
        if delay:
            time.sleep(delay)
        try:
            client = genai.Client(api_key=api_key, http_options={"timeout": 45000})
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={"temperature": temperature},
            )
            txt = (response.text or "").strip()
            try:
                with db_session() as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO ai_cache (cache_key, model, response_text) VALUES (?, ?, ?)",
                        (cache_key, model, txt),
                    )
            except Exception:
                pass
            return True, txt
        except Exception as e:
            last_err = str(e)
            logger.warning("Gemini attempt %d failed: %s", attempt + 1, last_err)
            if not any(code in last_err for code in ("429", "500", "502", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE")):
                break

    if "429" in last_err or "RESOURCE_EXHAUSTED" in last_err:
        return False, "Gemini rate limit reached (429). Please wait a moment and try again."
    return False, f"AI service temporarily unavailable: {last_err[:180]}"


def generate_practice_question(
    subject_code: str,
    topic: str,
    question_type: str,
    difficulty: str,
    rag_context: dict,
    regenerate: bool = False,
) -> dict:
    subj = SUBJECTS.get(subject_code, {})
    subj_name = subj.get("name", subject_code)
    limited = bool(rag_context.get("limited_grounding"))
    grounding_rule = (
        "\nIMPORTANT GROUNDING RULE: Module coverage for this subject is limited in the local corpus. "
        "If a specific statutory detail is not covered in the provided material, state 'not covered in the provided material' instead of filling gaps from memory.\n"
        if limited else ""
    )

    prompt = f"""You are a Senior ICSI Paper Setter & Examiner for CS Professional Programme (Syllabus 2022) — December 2026 Examination.
The student is a CA (Chartered Accountancy) student appearing for CS Professional in December 2026.

Subject: {subj_name} (Paper Code: {subject_code})
Target Topic: {topic}
Question Type: {question_type}
Difficulty: {difficulty}
{grounding_rule}
GROUNDED REFERENCE MATERIAL (ICSI Modules, Dec 2026 Amendments, Past Papers):
{rag_context.get('context_text', '')[:12000]}

TASK:
Create 1 authentic, high-yield CS Professional December 2026 practice question (with sub-parts if appropriate, e.g., (a) and (b), totaling 8 to 15 marks) matching ICSI's exact December 2026 exam style.
If relevant December 2026 amendments exist in the reference material above, incorporate them!

Return your response in valid JSON with these exact keys:
{{
  "title": "Short descriptive title of the question",
  "marks": 10,
  "question_type": "{question_type}",
  "question_body": "Full exam question text in clean Markdown (realistic corporate scenario / drafting prompt / practical problem with sub-parts and marks per part)",
  "model_answer": "Detailed ICSI Guideline-style answer in clean Markdown citing ONLY verified Sections, SEBI Regulations, Secretarial Standards (SS-1/SS-2), or Case Laws from the reference material, structured with **Legal Provisions**, **Analysis**, and **Conclusion**.",
  "examiner_tips": "2-3 crisp tips specifically for a CA student (e.g. ICSI presentation, statutory keywords, common pitfalls)."
}}
Return ONLY raw JSON without markdown fences."""

    ok, text = _call_gemini(prompt, temperature=0.45, bypass_cache=regenerate)
    ctx_text = rag_context.get("context_text", "")
    if ok:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]
        try:
            data = json.loads(cleaned.strip())
            data["ai_powered"] = True
        except Exception:
            data = {
                "ai_powered": True,
                "title": f"{subj.get('short', '')} Practice — {topic}",
                "marks": 10,
                "question_type": question_type,
                "question_body": text,
                "model_answer": "See generated response above.",
                "examiner_tips": subj.get("ca_focus_tip", ""),
            }
        combined_out = f"{data.get('question_body', '')}\n{data.get('model_answer', '')}\n{data.get('examiner_tips', '')}"
        data["citation_report"] = verify_citations(combined_out, ctx_text)
        data["limited_grounding"] = limited
        data["sources"] = rag_context.get("sources", [])
        return data

    # Offline / No-API-Key fallback grounded in retrieved PYQs & Amendments
    pyqs = rag_context.get("pyqs", [])
    amends = rag_context.get("amendments", [])
    sample_q = pyqs[0]["question_text"] if pyqs else f"Examine the legal provisions and compliance requirements relating to {topic} under {subj_name} (incorporating updates up to May 2026 for December 2026 attempt)."
    sample_a = pyqs[0].get("answer_text") or (amends[0]["content"] if amends else "Configure your Gemini API Key in Settings to generate full custom AI questions and ICSI Guideline Answers.")
    out = {
        "ai_powered": False,
        "error": text,
        "title": f"[Offline PYQ/Reference Mode] {topic}",
        "marks": pyqs[0]["marks"] if pyqs and pyqs[0]["marks"] else 10,
        "question_type": question_type,
        "question_body": sample_q,
        "model_answer": sample_a[:3500],
        "examiner_tips": f"{subj.get('ca_focus_tip', '')} (Note: Add your Gemini API key in Settings to unlock live custom AI question generation.)",
        "limited_grounding": limited,
        "sources": rag_context.get("sources", []),
    }
    out["citation_report"] = verify_citations(f"{sample_q}\n{sample_a[:3500]}", ctx_text)
    return out


def evaluate_student_answer(
    subject_code: str,
    question_text: str,
    model_answer: str,
    user_answer: str,
    question_type: str = "Case Study",
    total_marks: float = 10.0,
) -> dict:
    rubric = derive_or_load_rubric(
        subject_code=subject_code,
        question_text=question_text,
        model_answer=model_answer,
        total_marks=total_marks,
        question_type=question_type,
        llm_caller=_call_gemini,
    )
    return grade_against_rubric(
        subject_code=subject_code,
        question_text=question_text,
        model_answer=model_answer,
        user_answer=user_answer,
        rubric=rubric,
        question_type=question_type,
        llm_caller=_call_gemini,
    )


def predict_dec2026_questions(subject_code: str, trend_data: dict, rag_context: dict) -> dict:
    subj = SUBJECTS.get(subject_code, {})
    top_preds = trend_data.get("predictions", [])[:6]
    summary_lines = [
        f"- {p['topic']} (Prob: {p['probability']}%, Past appearances: {p['appearances']}, "
        f"In Dec 2026 Amendment: {p['in_amendment']}, Expected Type: {p['dominant_type']})"
        for p in top_preds
    ]

    prompt = f"""You are an expert ICSI CS Professional Exam Strategist for December 2026.
Subject: {subj.get('name', subject_code)} (Code: {subject_code})

5-CYCLE STATISTICAL TREND ANALYSIS (June 2024 – June 2026):
Total Past Questions Analyzed: {trend_data.get('total_questions_analyzed', 0)}
Question Type Distribution: {json.dumps(trend_data.get('type_counts', {}))}
Top Predicted Topics:
{chr(10).join(summary_lines)}

RECENT DEC 2026 AMENDMENTS & MODULE CONTEXT:
{rag_context.get('context_text', '')[:11000]}

TASK:
Predict the 5 MOST PROBABLE questions/areas for the **December 2026** CS Professional exam in this subject.
For each prediction, craft a realistic probable exam question and explain WHY it is highly likely in Dec 2026 (e.g., May 2026 amendment, 2-attempt gap since Dec 2025/June 2025, SEBI/IBC/Companies Act recent focus).

Return valid JSON ONLY:
{{
  "exam_strategy_summary": "2-3 sentence strategic overview for December 2026",
  "predicted_questions": [
    {{
      "rank": 1,
      "topic": "Topic name",
      "probability": 92,
      "expected_marks": "5-8 marks",
      "question_type": "Case Study / Drafting / Practical / Analytical",
      "probable_question": "Realistic exam-style question",
      "why_dec_2026": "Clear data-backed rationale (amendment / rotation / trend)",
      "key_provisions_to_cite": ["Section / Regulation / Standard 1", "Point 2"]
    }}
  ]
}}"""

    ok, text = _call_gemini(prompt, temperature=0.35)
    ctx_text = rag_context.get("context_text", "")
    if ok:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0]
        try:
            data = json.loads(cleaned.strip())
            data["ai_powered"] = True
        except Exception:
            data = {"ai_powered": True, "exam_strategy_summary": text, "predicted_questions": []}
        data["citation_report"] = verify_citations(json.dumps(data), ctx_text)
        return data

    # Statistical fallback without API key
    fallback_qs = []
    for i, p in enumerate(top_preds[:5], 1):
        fallback_qs.append({
            "rank": i,
            "topic": p["topic"],
            "probability": p["probability"],
            "expected_marks": "5–10 marks",
            "question_type": p["dominant_type"],
            "probable_question": f"Expect a {p['dominant_type']} question testing {p['topic']} — especially practical application and statutory compliance.",
            "why_dec_2026": p["rationale"],
            "key_provisions_to_cite": ["Refer ICSI Study Module & Dec 2026 Supplement"],
        })
    return {
        "ai_powered": False,
        "error": text,
        "exam_strategy_summary": f"Statistical prediction based on {trend_data.get('total_questions_analyzed', 0)} past questions and Dec 2026 amendment cross-referencing. Add a Gemini API key in Settings for full AI-authored probable questions.",
        "predicted_questions": fallback_qs,
    }


def summarize_amendments(subject_code: str, amendment_chunks: list[dict]) -> dict:
    subj = SUBJECTS.get(subject_code, {})
    if not amendment_chunks:
        return {
            "ai_powered": False,
            "summary": "No December 2026 Amendment Supplement chunks found for this subject.",
        }

    joined = "\n\n".join(f"[p.{c['page_num']}] {c['content']}" for c in amendment_chunks[:8])
    prompt = f"""Summarize these December 2026 ICSI Amendment Supplement excerpts for {subj.get('name', subject_code)} ({subject_code}) into concise, high-yield exam revision notes.
Highlight:
1. Key Legislative / SEBI / MCA / IBBI Changes (up to 31st May 2026)
2. Direct Exam Impact (what new case study or question can be framed in Dec 2026)

EXCERPTS:
{joined[:12000]}

Format cleanly in Markdown with bullet points and bold section numbers."""

    ok, text = _call_gemini(prompt, temperature=0.3)
    if ok:
        return {
            "ai_powered": True,
            "summary": text,
            "citation_report": verify_citations(text, joined),
        }
    return {
        "ai_powered": False,
        "summary": "Gemini API key not configured. Showing raw indexed amendment excerpts below.",
        "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
    }


def generate_mock_paper(subject_code: str, trend_data: dict, rag_context: dict) -> dict:
    """Generate a 100-Mark Predicted Mock Paper matching the real ICSI subject structure."""
    subj = SUBJECTS.get(subject_code, {})
    struct = PAPER_STRUCTURES.get(
        subject_code,
        {"num_questions": 6, "marks_split": [20, 15, 15, 20, 15, 15], "choice_note": "Standard 6-question 100-mark paper", "case_study_share": "20%"},
    )
    num_q = struct["num_questions"]
    marks_split = struct["marks_split"]
    top_preds = trend_data.get("predictions", [])[:num_q]
    topics_str = ", ".join(f"{p['topic']} ({p['dominant_type']})" for p in top_preds)

    prompt = f"""You are the Chief Paper Setter for ICSI CS Professional Programme (Syllabus 2022) — December 2026.
Create a complete **100-Mark, 3-Hour Mock Question Paper** matching the exact ICSI pattern for this paper:
Subject: {subj.get('name', subject_code)} (Code: {subject_code})
Number of Questions: {num_q}
Marks per Question: {marks_split} (Total = 100 marks)
Paper Structure Note: {struct['choice_note']}
Target Case-Study Share: {struct['case_study_share']}

HIGH-PROBABILITY DEC 2026 TOPICS TO TEST:
{topics_str}

GROUNDED REFERENCE MATERIAL (Modules, Dec 2026 Amendments, PYQs):
{rag_context.get('context_text', '')[:12000]}

Format as valid JSON ONLY:
{{
  "paper_title": "ICSI CS Professional Mock Test — December 2026 ({subj.get('short', subject_code)})",
  "total_marks": 100,
  "time_allowed": "3 Hours",
  "structure_note": "{struct['choice_note']}",
  "questions": [
    {{
      "q_num": "Question 1",
      "marks": {marks_split[0]},
      "topic": "Topic tested",
      "question_text": "Full question with sub-parts (a), (b), etc. in Markdown",
      "marking_key": "Concise bullet-point ICSI guideline answer & section citations in Markdown"
    }}
  ]
}}
Include exactly {num_q} questions matching {marks_split}."""

    ok, text = _call_gemini(prompt, temperature=0.4)
    ctx_text = rag_context.get("context_text", "")
    if ok:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0]
        try:
            data = json.loads(cleaned.strip())
            data["ai_powered"] = True
            for i, q in enumerate(data.get("questions") or []):
                m = int(q.get("marks") or marks_split[min(i, len(marks_split) - 1)])
                q["marks"] = m
                q["suggested_minutes"] = round(m * 1.8)
            data["structure_note"] = data.get("structure_note") or struct["choice_note"]
            data["limited_grounding"] = bool(rag_context.get("limited_grounding"))
            data["citation_report"] = verify_citations(json.dumps(data), ctx_text)
            return data
        except Exception:
            pass

    # Offline fallback: assemble real PYQs matching real paper structure
    pyqs = rag_context.get("pyqs", [])
    fallback_qs = []
    for idx in range(num_q):
        p = top_preds[idx] if idx < len(top_preds) else {"topic": "Core Syllabus Topic", "dominant_type": "Case Study"}
        pyq_match = pyqs[idx] if idx < len(pyqs) else None
        m = marks_split[idx] if idx < len(marks_split) else 15
        fallback_qs.append({
            "q_num": f"Question {idx + 1}",
            "marks": m,
            "suggested_minutes": round(m * 1.8),
            "topic": p["topic"],
            "question_text": (pyq_match["question_text"][:1500] if pyq_match else f"Examine the statutory framework and practical application of **{p['topic']}** with reference to recent May 2026 updates."),
            "marking_key": (pyq_match["answer_text"][:1500] if pyq_match and pyq_match.get("answer_text") else "Configure `GEMINI_API_KEY` in Settings to generate full custom 100-mark AI mock papers and marking keys."),
        })
    return {
        "ai_powered": False,
        "offline_label": "Offline Curated PYQ + Trend Assembly (Not AI-generated)",
        "paper_title": f"Mock Paper — {subj.get('short', subject_code)} (Offline Curated PYQ + Trend Assembly)",
        "total_marks": 100,
        "time_allowed": "3 Hours",
        "structure_note": struct["choice_note"],
        "limited_grounding": bool(rag_context.get("limited_grounding")),
        "questions": fallback_qs,
    }


def draft_unofficial_pyq_answer(question_row: dict, rag_context: dict) -> dict:
    """Draft an unofficial AI answer for a PYQ that has no official ICSI Guideline Answer."""
    code = question_row.get("subject_code", "")
    subj = SUBJECTS.get(code, {})
    limited = bool(rag_context.get("limited_grounding"))
    ctx_text = rag_context.get("context_text", "")
    grounding_rule = (
        "If any statutory detail is not covered in the provided material, explicitly state 'not covered in the provided material' instead of guessing."
        if limited else
        "Cite ONLY verified Sections, Regulations, Secretarial Standards, and Forms from the reference material."
    )

    prompt = f"""You are an ICSI CS Professional Examiner drafting an UNOFFICIAL study-aid answer for a Past Year Question that lacks an official Guideline Answer.
Subject: {subj.get('name', code)} ({code}) | Session: {question_row.get('session')} | {question_row.get('question_num')}
{grounding_rule}

QUESTION:
{question_row.get('question_text', '')[:3000]}

REFERENCE MATERIAL:
{ctx_text[:10000]}

Write a structured ICSI-style answer in clean Markdown (**Legal Provisions**, **Analysis**, **Conclusion**)."""

    ok, text = _call_gemini(prompt, temperature=0.25)
    if ok:
        return {
            "ai_powered": True,
            "unofficial": True,
            "label": "AI-generated, unofficial study aid (verify against ICSI modules)",
            "draft_answer": text,
            "limited_grounding": limited,
            "sources": rag_context.get("sources", []),
            "citation_report": verify_citations(text, ctx_text),
        }
    return {
        "ai_powered": False,
        "unofficial": True,
        "label": "Offline Mode — Gemini API Key required to draft unofficial answer",
        "draft_answer": f"Could not generate AI draft ({text}). Use the retrieved sources below to check ICSI modules.",
        "limited_grounding": limited,
        "sources": rag_context.get("sources", []),
        "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
    }


def transcribe_and_match_handwritten_sheets(files_payload: list[dict], questions: list[dict]) -> dict:
    """
    Transcribe ordered handwritten answer-sheet images/PDFs using Gemini Vision
    and match each answer (even out-of-order or multi-page) to the Mock Paper questions.
    files_payload: [{"filename": str, "mime_type": str, "bytes": bytes}, ...]
    questions: [{"q_num": "Question 1", "topic": str, "marks": int, "question_text": str}, ...]
    """
    api_key = get_api_key()
    if not api_key:
        return {"ok": False, "error": "GEMINI_API_KEY is not configured. Add your key in Settings to use handwritten OCR."}
    if not files_payload:
        return {"ok": False, "error": "Please upload at least one image (JPG/PNG) or PDF of your handwritten answers."}

    q_summary = "\n".join(
        f"- {q.get('q_num')}: ({q.get('marks')} marks) Topic: {q.get('topic')} | {str(q.get('question_text', ''))[:220]}"
        for q in questions
    )

    prompt = f"""You are an expert ICSI CS Professional exam evaluator transcribing a student's handwritten answer sheets.
The student uploaded {len(files_payload)} page/file(s) in order. Answers may span multiple pages or be written out of order (e.g., Q4 before Q1).

MOCK PAPER QUESTIONS:
{q_summary}

TASK:
1. Read every handwritten page carefully, preserving exact Section/Regulation/SS-1/SS-2 numbers, headings, and legal phrasing.
2. Mark any genuinely unreadable word as `[illegible]`.
3. Match each handwritten answer block to its exact `q_num` from the list above (e.g., "Question 1", "Question 2").
4. Return ONLY valid JSON matching this schema:
{{
  "matched": [
    {{
      "q_num": "Question 1",
      "pages": "1-2",
      "confidence": "high | medium | low",
      "transcribed_text": "Full faithful transcription of the student's answer for this question"
    }}
  ],
  "unmapped_notes": "Any text that could not be matched to a question number (or empty string)"
}}"""

    parts = [prompt]
    for f in files_payload:
        parts.append(types.Part.from_bytes(data=f["bytes"], mime_type=f["mime_type"]))

    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if model == "gemini-2.5-flash":
        model = "gemini-3.5-flash-lite"

    last_err = ""
    for attempt, delay in enumerate((0, 1, 2)):
        if delay:
            time.sleep(delay)
        try:
            client = genai.Client(api_key=api_key, http_options={"timeout": 60000})
            resp = client.models.generate_content(
                model=model,
                contents=parts,
                config={"temperature": 0.1},
            )
            raw = (resp.text or "").strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
            parsed = json.loads(raw)
            return {
                "ok": True,
                "matched": parsed.get("matched") or [],
                "unmapped_notes": parsed.get("unmapped_notes") or "",
            }
        except Exception as e:
            last_err = str(e)
            logger.warning("Handwritten OCR attempt %d failed: %s", attempt + 1, last_err)

    return {"ok": False, "error": f"Handwritten OCR failed: {last_err[:180]}"}
