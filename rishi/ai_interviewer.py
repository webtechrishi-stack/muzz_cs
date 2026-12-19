import json
from core.ai_engine import _call_gemini
from rishi.catalog import EXP_BANDS


def _strip_json(raw: str) -> str:
    s = (raw or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[-1].rsplit("```", 1)[0]
    return s.strip()


def evaluate_lab_submission(domain: str, exp_band: str, title: str, prompt_txt: str, user_code: str, reference_solution: str) -> dict:
    band = EXP_BANDS.get(exp_band, EXP_BANDS["2-4"])
    prompt = f"""You are a Staff/Principal {domain} Interviewer at a top tech company (MAANG / Databricks / OpenAI).
Candidate Experience Band: {band['label']}
Calibration Depth: {band['depth']}

QUESTION ({title}):
{prompt_txt}

REFERENCE OPTIMAL SOLUTION:
{reference_solution}

CANDIDATE SUBMISSION:
{user_code[:4000]}

Evaluate strictly for the {exp_band} years band. Return ONLY valid JSON:
{{
  "score": 8.0,
  "max_score": 10.0,
  "verdict": "Strong Hire / Hire / Lean Hire / No Hire",
  "complexity_or_plan": "Time/Space Big-O or SQL scan/shuffle analysis",
  "rubric": [
    {{"criterion": "Correctness & Edge Cases", "awarded": 3.5, "available": 4.0, "note": "..."}},
    {{"criterion": "Efficiency / Scale", "awarded": 2.5, "available": 3.0, "note": "..."}},
    {{"criterion": "Code Clarity & Idioms", "awarded": 2.0, "available": 3.0, "note": "..."}}
  ],
  "improvements": ["specific improvement 1", "improvement 2"],
  "scale_followup": "1 realistic follow-up question an interviewer would ask next at {exp_band} yrs"
}}"""

    ok, text = _call_gemini(prompt, temperature=0.2)
    if ok:
        try:
            data = json.loads(_strip_json(text))
            data["ai_powered"] = True
            return data
        except Exception:
            pass
    return {
        "ai_powered": False,
        "score": 0.0,
        "max_score": 10.0,
        "verdict": "Offline Mode",
        "complexity_or_plan": "Configure GEMINI_API_KEY in Settings for live Staff Interviewer rubric grading.",
        "rubric": [],
        "improvements": ["Compare your solution against the Reference Optimal Solution."],
        "scale_followup": f"How would this behave at 100x data scale ({exp_band} yrs expectation)?",
    }


def evaluate_system_design(exp_band: str, title: str, prompt_txt: str, user_design: str) -> dict:
    band = EXP_BANDS.get(exp_band, EXP_BANDS["2-4"])
    prompt = f"""You are a Principal AI & Data Engineering Architect grading a System Design / Production Debugging interview.
Candidate Experience Band: {band['label']}
Calibration Depth: {band['depth']}

SCENARIO ({title}):
{prompt_txt}

CANDIDATE'S DESIGN / DEBUGGING WALKTHROUGH:
{user_design[:5000]}

Grade on the 7-Pillar Rubric (total 35 marks, 5 per pillar). Return ONLY valid JSON:
{{
  "score": 26.0,
  "max_score": 35.0,
  "verdict": "Strong Hire / Hire / Lean Hire / Needs Depth",
  "pillars": [
    {{"pillar": "Requirements & SLAs", "awarded": 4.0, "available": 5.0, "feedback": "..."}},
    {{"pillar": "Storage & Schema / Indexing", "awarded": 4.0, "available": 5.0, "feedback": "..."}},
    {{"pillar": "Compute & Streaming/Batch", "awarded": 4.0, "available": 5.0, "feedback": "..."}},
    {{"pillar": "GenAI / Retrieval Layer", "awarded": 3.5, "available": 5.0, "feedback": "..."}},
    {{"pillar": "Observability & Evals", "awarded": 3.5, "available": 5.0, "feedback": "..."}},
    {{"pillar": "Failure Modes & Recovery", "awarded": 3.5, "available": 5.0, "feedback": "..."}},
    {{"pillar": "Cost / FinOps Math", "awarded": 3.5, "available": 5.0, "feedback": "..."}}
  ],
  "blind_spots": ["missing trade-off or bottleneck 1", "blind spot 2"],
  "probing_followup": "Tough Principal-level follow-up question"
}}"""

    ok, text = _call_gemini(prompt, temperature=0.25)
    if ok:
        try:
            data = json.loads(_strip_json(text))
            data["ai_powered"] = True
            return data
        except Exception:
            pass
    return {
        "ai_powered": False,
        "score": 0.0,
        "max_score": 35.0,
        "verdict": "Offline Mode",
        "pillars": [],
        "blind_spots": ["Configure GEMINI_API_KEY in Settings for full 7-pillar Architecture Rubric grading."],
        "probing_followup": "What happens if Kafka/Vector DB experiences a 10x burst or node failure?",
    }


def generate_custom_interview_question(domain: str, exp_band: str, company_track: str, topic: str) -> dict:
    band = EXP_BANDS.get(exp_band, EXP_BANDS["2-4"])
    prompt = f"""You are a Staff Interviewer at {company_track}.
Create 1 realistic interview question for a **{domain}** candidate with **{band['label']}** experience.
Focus Area: {topic or band['focus']}

Return ONLY valid JSON:
{{
  "title": "Concise question title",
  "company_tag": "{company_track}",
  "q_type": "Query / Coding / Concept Deep-Dive / Production Debugging / Architecture",
  "prompt": "Clear problem statement with constraints/SLAs in Markdown",
  "hints": ["Hint 1", "Hint 2"],
  "solution": "Optimal solution & architectural explanation in Markdown",
  "followup_traps": "2 realistic interviewer follow-up traps for {exp_band} yrs"
}}"""

    ok, text = _call_gemini(prompt, temperature=0.45, bypass_cache=True)
    if ok:
        try:
            data = json.loads(_strip_json(text))
            data["ai_powered"] = True
            return data
        except Exception:
            pass
    return {
        "ai_powered": False,
        "title": f"[{company_track}] {domain} ({exp_band} yrs)",
        "company_tag": company_track,
        "q_type": "Concept Deep-Dive",
        "prompt": f"Configure `GEMINI_API_KEY` in Settings to generate custom {company_track} questions on **{topic or domain}**.",
        "hints": ["Use the curated Top-Company Question Bank below."],
        "solution": "",
        "followup_traps": "",
    }


def ask_tech_mentor(message: str, exp_band: str, domain: str, history: list[dict]) -> str:
    band = EXP_BANDS.get(exp_band, EXP_BANDS["2-4"])
    hist_txt = "\n".join(f"{'Rishi' if h['role']=='user' else 'Tech Mentor'}: {h['content'][:900]}" for h in history[-8:])
    prompt = f"""You are **Tech Mentor**, a Principal AI & Data Engineering Interviewer (MAANG / Databricks / OpenAI experience).
You are coaching **Rishi** targeting **{band['label']}** roles in **{domain}**.
Calibration: {band['depth']}

Rules:
- Be crisp, practical, and production-oriented (code snippets, SQL window functions, Spark configs, RAG/LLM latency & cost math).
- Always highlight **"Why Not X?"** trade-offs and **"Interviewer Trap"** callouts.
- If Rishi asks `/sql`, `/python`, `/spark`, `/genai`, `/rag`, `/design`, `/debug`, `/cost`, or `/company <name>`, tailor your response directly to that slash command.
- End with 1 probing follow-up question to test Rishi's depth.

CONVERSATION HISTORY:
{hist_txt or '(Start of session)'}

RISHI'S MESSAGE:
{message}"""

    ok, text = _call_gemini(prompt, temperature=0.35)
    if ok:
        return text
    return f"> **Setup Required:** Configure `GEMINI_API_KEY` in Settings to chat with Tech Mentor.\n\n*(Offline note: {text})*"
