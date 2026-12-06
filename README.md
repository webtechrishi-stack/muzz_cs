# CS Prof. AI — ICSI CS Professional (Syllabus 2022) December 2026 Prep

An AI-powered Flask + SQLite (FTS5) + Google Gemini exam preparation cockpit built for CA students appearing in the **ICSI CS Professional Programme (Syllabus 2022) — December 2026 Attempt**.

---

## Paper Codes & Groupings (Syllabus 2022)

* **Group 1:**
  * Core: `531` (ESG – Principles & Practice), `532` (Drafting, Pleadings & Appearances), `533` (Compliance Management, Audit & Due Diligence)
  * Paper 4 (Elective 1 – Open Book): `541` (CSRSG), `542` (IFA), `543` (IPRLP), `544` (AIDACS), `545` (ADTLP) *(plus `4.6 IFSCA` in June 2026 Group 1 paper)*
* **Group 2:**
  * Core: `535` (Strategic Management & Corporate Finance), `536` (Corporate Restructuring, Valuation & Insolvency)
  * Paper 7 (Elective 2 – Open Book): `551` (AMC), `552` (GSTCTP), `553` (LLP), `554` (BILP), `555` (INBLP)

---

## Key Features

1. **Citation Verifier (`core/citation_check.py`):** Extracts & normalizes `Section`, `Rule`, `Regulation`, `SS-1/SS-2`, `Form`, and `Schedule` references from every AI response and verifies them against retrieved context (`VERIFIED` green), full corpus (`IN_CORPUS` amber), or flags ungrounded citations (`UNVERIFIED` red).
2. **2-Step Point-Level Rubric Evaluator (`core/rubric.py`):** Derives & caches `0.5`-mark rubrics from Model Guideline Answers in `question_rubrics`, grades student answers point-by-point calibrated with real DB guideline anchors, checks ICSI structure (`Case Study`, `Drafting`, `Short Answer`), and flags contradictions.
3. **Grounded RAG with Legal Synonyms (`core/rag.py`):** Normalizes `Sec.`/`S.`/`Section` and expands abbreviations (`MR-3`, `LODR`, `CIRP`, `BRSR`, `SS-1/SS-2`, etc.), returns clickable `sources` chips opening original chunks, labels limited-grounding papers, and provides clearly labelled unofficial AI-drafted answers for the `109` PYQs lacking official answers.
4. **Backtested December 2026 Predictor (`core/predictor.py`, `BACKTEST.md`):** Calibrated via walk-forward backtest across `December 2025` and `June 2026` (`90.7%` avg Top-5 hit rate, `94.4%` marks coverage; `rotation_gap_bonus` disabled after backtest showed no gain). Displays **Evergreen**, **Amendment-driven**, and **Cyclical/Other** tiers with *"Revision priority, not a guarantee"* and a **Syllabus Coverage Tracker**.
5. **Realistic 100-Mark Mock Exam Simulator (`/mock-exam`):** Uses per-subject real paper structures (`PAPER_STRUCTURES`), `~1.8 min/mark` time budgets, per-question timers, 3-hour countdown, and full-paper submission through the Phase 2 rubric evaluator.
6. **Student Tools (`/study-hub`, `/amendments`, `/bookmarks`):** Weak-Topic Tracker, Last-Week Day-by-Day Planner, SM-2 Spaced-Repetition Flashcards with **Anki CSV export**, Amendment ↔ PYQ linking, and Last-Day Revision Pack Markdown/PDF export.
7. **Ask CS Mentor Chatbot (`/chat`, `core/chat_engine.py`):** Streaming SSE faculty tutor with 10-intent classification, follow-up query rewriting, mode chips (`Explain`, `Case Study`, `Drafting`, `Quick Revision`, `Amendments`, `Exam Strategy`, `Review My Answer`), slash commands (`/explain`, `/case`, `/draft`, `/quiz`, etc.), curated DB exam-strategy docs, student-aware greeting & Doubt Log, stress/cheating guardrails, citation verification, and 30-question evaluation (`CHAT_EVAL.md`).
8. **Reliability & Security:** Gemini `45s` timeout + exponential backoff, SQLite `ai_cache` with `regenerate` bypass, `DOMPurify` XSS sanitization, daily auto-backups (last 7 kept), `/health` endpoint, and Light/Dark theme switch.

---

## Coverage Matrix (Post-Phase 3 DB Fix)
See [AUDIT.md](AUDIT.md) for the full pre-upgrade audit and [BACKTEST.md](BACKTEST.md) for predictor backtest results.
- `531 (ESG)`: 54 PYQs (54 ans), 2,340 module chunks, 152 Dec '26 amendment chunks
- `532 (DPA)`: 19 PYQs (8 ans), 1,817 module chunks *(fixed from `GEN`)*, 86 Dec '26 amendment chunks
- `533 (CMADD)`: 30 PYQs (30 ans), 1,855 module chunks *(fixed from `GEN`)*, 47 Dec '26 amendment chunks
- `535 (SMCF)`: 76 PYQs (76 ans), 0 module chunks, 76 Dec '26 amendment chunks *(limited grounding)*
- `536 (CRVI)`: 20 PYQs (6 ans), 0 module chunks, 87 Dec '26 amendment chunks *(limited grounding)*
- Electives (`541–545`, `551–555`): 292 PYQs across 10 papers, 0 module/amendment chunks *(limited grounding)*

---

## Setup & Commands

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure API key (optional for offline mode, required for live Gemini AI)
copy .env.example .env
# Edit .env and set GEMINI_API_KEY=...

# 3. Run test suite
python -m pytest

# 4. Run Flask app
python app.py
# Open http://127.0.0.1:5000
```
