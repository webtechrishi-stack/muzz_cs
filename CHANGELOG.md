# Changelog — CS Prof. AI (Dec 2026 Upgrade)

## Phase 0 — Read-Only Audit
- Backed up `data/cs_prep.db` to `data/backups/cs_prep_20261206_121912.db` and created git branch `upgrade-dec2026`.
- Produced `AUDIT.md` with full coverage matrix, per-subject paper structures, Group 1/Group 2 verification, and bug/risk inventory.

## Phase 1 — Citation Verifier
- Added `core/citation_check.py` with regex extraction, format normalization (`Sec.`/`S.`/`Section`), false-positive trap guards, and corpus whitelist verification (`VERIFIED`, `IN_CORPUS`, `UNVERIFIED`).
- Integrated citation verification into all AI outputs and rendered color-coded UI badges with tooltips.
- Added 34 unit tests in `tests/test_citation_check.py`.

## Phase 2 — Point-Level Rubric Evaluator
- Added `question_rubrics` table and `practice_history.rubric_result_json` additive migration in `core/db.py`.
- Built `core/rubric.py` for cached `0.5`-mark rubric derivation, anchor-calibrated grading (`temperature=0.1`, JSON schema validation + 1 retry), and question-type structure checks.
- Updated `templates/practice.html` with a green/amber/red rubric breakdown table and score range.
- Added 9 unit tests in `tests/test_rubric.py`.

## Phase 3 — Grounding & Retrieval
- Fixed `3,672` misfiled `GEN` module chunks (`532 DPA`: `1,817`, `533 CMADD`: `1,855`) non-destructively in `core/db.py` and fixed `resolve_subject_code()` in `core/pdf_parser.py`.
- Added `SYNONYM_MAP` in `config.py` and query normalization/expansion + broad fallback in `core/rag.py`.
- Added clickable `sources` chips (`/api/chunks/<id>`), limited-grounding warnings, and unofficial AI-drafted answers (`/api/pyqs/<id>/draft-answer`) for the 109 PYQs lacking official answers.

## Phase 4 — Predictor Validation & Honest Framing
- Built `scripts/backtest_predictor.py` and generated `BACKTEST.md` (90.7% avg Top-5 hit rate; disabled `rotation_gap_bonus` after backtest showed no gain).
- Reframed `templates/predictor.html` into Evergreen / Amendment-driven / Cyclical tiers with *"Revision priority, not a guarantee"*, historical stats, and an interactive Syllabus Coverage Tracker (`/api/syllabus/toggle`).

## Phase 5 — Mock Exam Fidelity
- Added `PAPER_STRUCTURES` in `config.py` matching real ICSI paper patterns (`6`-Q `100`-mark vs `4x25` Open Book).
- Added `~1.8 min/mark` time budgets, per-question timers, and `POST /api/mock-exam/submit` grading all answers via the Phase 2 rubric evaluator.

## Phase 6 — Student-Facing Features
- Built `core/study_tools.py` & `/study-hub`: Weak-Topic Tracker, Last-Week Day-by-Day Planner, SM-2 Spaced-Repetition Flashcards + Anki CSV export, Amendment ↔ PYQ linking, and Bookmarks Markdown/Print export.

## Phase 7 — Reliability & Hygiene
- Added `ai_cache` table, `45s` timeout, and exponential backoff for `429`/`5xx` in `core/ai_engine.py`.
- Added `DOMPurify` XSS sanitization in `static/js/app.js`, persistent footer disclaimer in `templates/base.html`, `/health` alias, logging, and daily auto-backups (last 7 kept) in `core/db.py`.
- Added `tests/test_core_upgrade.py`, updated `README.md`, and verified full `pytest` suite.

## Ask CS Mentor Chatbot (`feature-chatbot`)
- **Phases 1 & 2:** Added `chat_sessions`, `chat_messages`, `core/chat_engine.py` (10-intent classifier, follow-up query rewriting, prioritized RAG, streaming Gemini, citation verifier), and `/api/chat/*` SSE + CRUD + rate-limiting APIs.
- **Phase 3:** Built `/chat` UI (`templates/chat.html`, `static/js/chat.js`) with mode chips, styled callout cards, slash commands, "Review My Answer" rubric integration, and "Ask Mentor" buttons across PYQs, Practice, Amendments, and Predictor.
- **Phase 4:** Added `/api/chat/greeting` card, Doubt Log on `/study-hub`, curated `exam_strategy_docs` DB table, and stress/cheating guardrails.
- **Phase 5:** Added `scripts/eval_chat.py` (`CHAT_EVAL.md`), `tests/test_chatbot.py`, updated `README.md`, `USER_MANUAL.md`, and `CHANGELOG.md`.
