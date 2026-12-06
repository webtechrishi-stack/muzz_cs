import hashlib
import json
import os
import re
from config import SUBJECTS, DB_PATH
from core.db import db_session
from core.citation_check import verify_citations

VALID_CATEGORIES = {"law", "application", "conclusion", "format", "drafting_clause"}


def _half_round(val: float) -> float:
    return round(float(val) * 2.0) / 2.0


def _strip_json_fences(raw: str) -> str:
    s = (raw or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[-1]
        if s.endswith("```"):
            s = s.rsplit("```", 1)[0]
    return s.strip()


def _question_hash(question_text: str, total_marks: float) -> str:
    norm = re.sub(r"\s+", " ", (question_text or "").strip())
    payload = f"{norm}|{float(total_marks):.1f}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def normalize_rubric_points(raw_points: list[dict], total_marks: float) -> list[dict]:
    """Validate rubric points, enforce 0.5-mark granularity, and ensure sum == total_marks."""
    target = max(1.0, _half_round(total_marks))
    if not raw_points:
        return [{
            "point": "Relevant statutory provisions, analysis, and conclusion",
            "marks": target,
            "required_citation": None,
            "category": "law",
        }]

    cleaned = []
    for p in raw_points:
        if not isinstance(p, dict):
            continue
        desc = str(p.get("point") or "").strip()
        if not desc:
            continue
        cat = str(p.get("category") or "law").strip().lower()
        if cat not in VALID_CATEGORIES:
            cat = "law"
        m = _half_round(max(0.5, float(p.get("marks") or 1.0)))
        req_cit = p.get("required_citation")
        req_cit = str(req_cit).strip() if req_cit else None
        cleaned.append({
            "point": desc,
            "marks": m,
            "required_citation": req_cit,
            "category": cat,
        })

    if not cleaned:
        return normalize_rubric_points([], target)

    # Reconcile sum to exact target at 0.5 granularity
    current_sum = _half_round(sum(p["marks"] for p in cleaned))
    diff = _half_round(target - current_sum)
    if diff != 0:
        # Sort indices by marks descending so we adjust largest items without dropping below 0.5
        order = sorted(range(len(cleaned)), key=lambda i: cleaned[i]["marks"], reverse=True)
        step = 0.5 if diff > 0 else -0.5
        steps_needed = int(abs(diff) / 0.5)
        idx_ptr = 0
        guard = 0
        while steps_needed > 0 and guard < 200:
            i = order[idx_ptr % len(order)]
            if step > 0 or cleaned[i]["marks"] > 0.5:
                cleaned[i]["marks"] = _half_round(cleaned[i]["marks"] + step)
                steps_needed -= 1
            idx_ptr += 1
            guard += 1

    return cleaned


def check_answer_structure(user_answer: str, question_type: str) -> dict:
    """Check ICSI-expected answer structure by question type."""
    low = (user_answer or "").lower()
    qt = (question_type or "").lower()

    if "case" in qt:
        checks = [
            ("facts", any(k in low for k in ["fact", "given that", "in this case", "background", "ltd.", "company"])),
            ("issue", any(k in low for k in ["issue", "question for consideration", "whether", "point of determination"])),
            ("law", any(k in low for k in ["section", "sec.", "s.", "regulation", "reg.", "rule", "ss-1", "ss-2", "act,", "schedule"])),
            ("application ('in the instant case')", any(k in low for k in ["instant case", "present case", "applying", "here,", "facts of the case", "in the given case"])),
            ("conclusion", any(k in low for k in ["conclusion", "therefore", "hence", "thus", "conclude", "advise", "accordingly"])),
        ]
    elif "draft" in qt or "specimen" in qt:
        checks = [
            ("heading", any(k in low for k in ["deed of", "agreement", "resolution", "notice", "petition", "affidavit", "memorandum"])),
            ("parties", any(k in low for k in ["between", "first part", "second part", "hereinafter", "party", "parties"])),
            ("recitals", any(k in low for k in ["whereas", "recital", "background"])),
            ("operative clauses", any(k in low for k in ["now this", "witnesseth", "resolved that", "covenant", "terms and conditions", "hereby"])),
            ("execution/attestation", any(k in low for k in ["in witness whereof", "signed", "witness", "sd/-", "common seal", "for and on behalf"])),
            ("annexure/schedule", any(k in low for k in ["schedule", "annexure", "exhibit"])),
        ]
    else:
        bullet_lines = len(re.findall(r"(?:^|\n)\s*(?:\d+\.|\(\w+\)|[-*•])\s+", user_answer or ""))
        checks = [
            ("distinct points", bullet_lines >= 2 or len((user_answer or "").split("\n\n")) >= 2),
            ("statutory citations", any(k in low for k in ["section", "sec.", "s.", "regulation", "rule", "ss-", "form ", "schedule"])),
            ("conclusion", any(k in low for k in ["conclusion", "therefore", "hence", "thus", "summary"])),
        ]

    expected = [name for name, _ in checks]
    present = [name for name, ok in checks if ok]
    missing = [name for name, ok in checks if not ok]
    penalty_note = (
        f"Missing ICSI structure element(s): {', '.join(missing)}. Examiners deduct presentation/flow marks when these are omitted."
        if missing
        else "All expected ICSI structural elements are present."
    )
    return {
        "question_type": question_type or "Analytical / Compliance",
        "expected": expected,
        "present": present,
        "missing": missing,
        "penalty_note": penalty_note,
    }


def get_anchor_examples(subject_code: str) -> str:
    """Fetch 2 real guideline answers from cs_prep.db as ICSI scoring calibration anchors."""
    if not os.path.exists(DB_PATH):
        return ""
    try:
        with db_session() as conn:
            rows = conn.execute(
                """SELECT subject_short, session, question_num, marks, question_text, answer_text
                   FROM questions
                   WHERE LENGTH(TRIM(answer_text)) > 250 AND marks > 0
                   ORDER BY CASE WHEN subject_code = ? THEN 0 ELSE 1 END, year DESC
                   LIMIT 2""",
                (subject_code,),
            ).fetchall()
    except Exception:
        return ""

    if not rows:
        return ""
    blocks = []
    for i, r in enumerate(rows, 1):
        blocks.append(
            f"ANCHOR {i} ({r['subject_short']} {r['session']} {r['question_num']}, {r['marks']} marks):\n"
            f"Q: {r['question_text'][:400]}\n"
            f"Official Guideline Answer Style: {r['answer_text'][:600]}"
        )
    return "\n\n".join(blocks)


def _call_json_with_retry(llm_caller, prompt: str, validator_fn, temperature: float = 0.1):
    """Call LLM and validate JSON; retry once on malformed JSON or validation failure."""
    last_err = ""
    for attempt in range(2):
        p = prompt if attempt == 0 else (
            prompt + f"\n\nPREVIOUS ATTEMPT FAILED VALIDATION ({last_err}). Return ONLY strict valid JSON matching the schema."
        )
        ok, raw = llm_caller(p, temperature=temperature)
        if not ok:
            return False, raw
        try:
            data = json.loads(_strip_json_fences(raw))
            validator_fn(data)
            return True, data
        except Exception as e:
            last_err = str(e)
    return False, f"Malformed JSON after retry: {last_err}"


def derive_or_load_rubric(
    subject_code: str,
    question_text: str,
    model_answer: str,
    total_marks: float,
    question_type: str,
    llm_caller,
) -> dict:
    """Derive a point-level marking rubric (0.5 granularity) and cache it in question_rubrics."""
    target_marks = max(1.0, _half_round(total_marks or 10.0))
    q_hash = _question_hash(question_text, target_marks)

    # 1. Check cache
    if os.path.exists(DB_PATH):
        try:
            with db_session() as conn:
                row = conn.execute(
                    "SELECT rubric_json FROM question_rubrics WHERE question_hash = ?",
                    (q_hash,),
                ).fetchone()
                if row:
                    cached = json.loads(row["rubric_json"])
                    if cached.get("points"):
                        cached["cached"] = True
                        return cached
        except Exception:
            pass

    # 2. Derive via LLM
    prompt = f"""You are an ICSI CS Professional Head Examiner creating a strict marking scheme.
Subject Code: {subject_code} | Question Type: {question_type} | Total Marks: {target_marks}

QUESTION:
{question_text[:2500]}

MODEL GUIDELINE ANSWER:
{model_answer[:3500]}

Break the Model Guideline Answer into discrete scoring points.
Rules:
- Each point has "marks" in 0.5 increments (0.5, 1.0, 1.5, 2.0, etc.).
- Sum of all "marks" MUST equal {target_marks}.
- "category" MUST be one of: "law", "application", "conclusion", "format", "drafting_clause".
- "required_citation" is the exact Section/Regulation/SS/Form if applicable, else null.

Return ONLY valid JSON:
{{
  "total_marks": {target_marks},
  "points": [
    {{"point": "Cite Section 173 & SS-1 Para 1.3 for 7-day notice", "marks": 2.0, "required_citation": "Section 173", "category": "law"}}
  ]
}}"""

    def _validate(d):
        if not isinstance(d, dict) or not isinstance(d.get("points"), list) or not d["points"]:
            raise ValueError("Missing non-empty 'points' list")

    ok, result = _call_json_with_retry(llm_caller, prompt, _validate, temperature=0.1)
    if ok:
        points = normalize_rubric_points(result["points"], target_marks)
        rubric = {"total_marks": target_marks, "points": points, "cached": False, "ai_derived": True}
    else:
        # Offline / fallback deterministic rubric
        fallback_pts = [
            {"point": "Statutory Provisions & Legal Citations", "marks": _half_round(target_marks * 0.4), "required_citation": None, "category": "law"},
            {"point": "Application to Facts / Analytical Reasoning", "marks": _half_round(target_marks * 0.4), "required_citation": None, "category": "application"},
            {"point": "Conclusion & ICSI Presentation Format", "marks": _half_round(target_marks * 0.2), "required_citation": None, "category": "conclusion"},
        ]
        rubric = {
            "total_marks": target_marks,
            "points": normalize_rubric_points(fallback_pts, target_marks),
            "cached": False,
            "ai_derived": False,
        }

    # 3. Cache in DB (only if AI-derived or offline)
    if os.path.exists(DB_PATH) and rubric.get("ai_derived"):
        try:
            with db_session() as conn:
                conn.execute(
                    """INSERT OR IGNORE INTO question_rubrics
                       (question_hash, subject_code, question_type, total_marks, rubric_json)
                       VALUES (?, ?, ?, ?, ?)""",
                    (q_hash, subject_code, question_type, target_marks, json.dumps(rubric)),
                )
        except Exception:
            pass

    return rubric


def grade_against_rubric(
    subject_code: str,
    question_text: str,
    model_answer: str,
    user_answer: str,
    rubric: dict,
    question_type: str,
    llm_caller,
) -> dict:
    """Grade student answer point-by-point against the cached rubric with anchor calibration."""
    subj = SUBJECTS.get(subject_code, {})
    total_marks = float(rubric.get("total_marks") or 10.0)
    points = rubric.get("points") or []
    struct_check = check_answer_structure(user_answer, question_type)
    anchors = get_anchor_examples(subject_code)

    rubric_lines = json.dumps(points, indent=2)
    prompt = f"""You are a strict ICSI CS Professional Examiner grading a CA student's answer.
Subject: {subj.get('name', subject_code)} ({subject_code}) | Question Type: {question_type} | Total Marks: {total_marks}

ICSI SCORING CALIBRATION ANCHORS (match this strictness & citation expectation):
{anchors[:2500]}

QUESTION:
{question_text[:2500]}

MODEL GUIDELINE ANSWER:
{model_answer[:3000]}

MARKING RUBRIC (grade EVERY point in order):
{rubric_lines}

STUDENT'S WRITTEN ANSWER:
{user_answer[:4000]}

STRUCTURE CHECK DETECTED:
Missing structure elements: {struct_check['missing']}

INSTRUCTIONS:
- Grade each rubric point strictly in 0.5-mark increments between 0 and marks_available.
- For each point, quote the exact evidence from the student's answer, or write "not found".
- Identify any "wrong_statements" where the student's claim contradicts the Model Guideline Answer or statute.
- Return ONLY valid JSON matching this exact schema:
{{
  "point_scores": [
    {{
      "point": "Rubric point text",
      "category": "law",
      "marks_available": 2.0,
      "marks_awarded": 1.5,
      "evidence_quote": "exact quote or 'not found'",
      "reason": "one-line reason"
    }}
  ],
  "verdict": "Strong / Good / Needs Statutory Depth / Incomplete",
  "missing_points": ["missing statutory point 1"],
  "wrong_statements": ["contradiction 1 (or empty list if none)"],
  "structure_feedback": "Actionable feedback on answer structure",
  "ca_to_cs_tip": "Specific advice on adapting CA style to ICSI expectations",
  "improved_conclusion": "A crisp model concluding paragraph"
}}"""

    def _validate_grade(d):
        if not isinstance(d, dict) or not isinstance(d.get("point_scores"), list) or not d["point_scores"]:
            raise ValueError("Missing non-empty 'point_scores' list")

    ok, graded = _call_json_with_retry(llm_caller, prompt, _validate_grade, temperature=0.1)
    ref_ctx = f"{question_text}\n{model_answer}"

    if ok:
        normalized_rows = []
        total_awarded = 0.0
        for idx, rp in enumerate(points):
            g_row = graded["point_scores"][idx] if idx < len(graded["point_scores"]) else {}
            avail = float(rp["marks"])
            raw_aw = float(g_row.get("marks_awarded") or 0.0)
            awarded = min(avail, max(0.0, _half_round(raw_aw)))
            total_awarded = _half_round(total_awarded + awarded)
            status = "full" if awarded >= avail else ("partial" if awarded > 0 else "zero")
            normalized_rows.append({
                "point": rp["point"],
                "category": rp["category"],
                "marks_available": avail,
                "marks_awarded": awarded,
                "evidence_quote": str(g_row.get("evidence_quote") or "not found"),
                "reason": str(g_row.get("reason") or ""),
                "status": status,
            })

        delta = 0.5 if total_marks <= 10 else 1.0
        low_s = max(0.0, _half_round(total_awarded - delta))
        high_s = min(total_marks, _half_round(total_awarded + delta))
        out = {
            "ai_powered": True,
            "rubric_cached": bool(rubric.get("cached")),
            "point_scores": normalized_rows,
            "total_awarded": total_awarded,
            "total_marks": total_marks,
            "score_range": {"low": low_s, "high": high_s},
            "score_estimate": f"{total_awarded:g} / {total_marks:g}",
            "verdict": str(graded.get("verdict") or "Evaluated"),
            "strengths": [r["point"] for r in normalized_rows if r["status"] in ("full", "partial")][:4],
            "missing_points": graded.get("missing_points") or [],
            "wrong_statements": graded.get("wrong_statements") or [],
            "structure_check": struct_check,
            "structure_feedback": str(graded.get("structure_feedback") or struct_check["penalty_note"]),
            "ca_to_cs_tip": str(graded.get("ca_to_cs_tip") or subj.get("ca_focus_tip", "")),
            "improved_conclusion": str(graded.get("improved_conclusion") or ""),
        }
        out["citation_report"] = verify_citations(json.dumps(out), ref_ctx)
        return out

    # Offline fallback
    fallback_rows = [
        {
            "point": p["point"],
            "category": p["category"],
            "marks_available": p["marks"],
            "marks_awarded": 0.0,
            "evidence_quote": "Offline mode",
            "reason": f"Configure GEMINI_API_KEY for point-level grading ({graded})",
            "status": "zero",
        }
        for p in points
    ]
    return {
        "ai_powered": False,
        "rubric_cached": bool(rubric.get("cached")),
        "point_scores": fallback_rows,
        "total_awarded": 0.0,
        "total_marks": total_marks,
        "score_range": {"low": 0.0, "high": 0.0},
        "score_estimate": "API Key Needed",
        "verdict": "Offline Mode",
        "strengths": ["Your answer has been saved locally."],
        "missing_points": [f"Configure GEMINI_API_KEY in Settings for point-level ICSI examiner grading. ({graded})"],
        "wrong_statements": [],
        "structure_check": struct_check,
        "structure_feedback": struct_check["penalty_note"],
        "ca_to_cs_tip": subj.get("ca_focus_tip", ""),
        "improved_conclusion": "Compare your response against the Model Guideline Answer above.",
        "citation_report": {"citations": [], "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0}},
    }
