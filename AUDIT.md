# Phase 0 Audit Report — CS Prof. AI (Dec 2026 Upgrade)

**Branch:** `upgrade-dec2026`  
**Baseline Backup:** `data/backups/cs_prep_20261206_121912.db`  
**Audit Mode:** Read-only inspection of codebase & `data/cs_prep.db`

---

## 1. Project & Architecture Map

### Entry Point & Config
- **`app.py`** — Flask app (`17` routes):
  - **Pages (7):** `/` (`dashboard`), `/pyqs` (`pyq_explorer`), `/practice` (`practice_studio`), `/predictor` (`predictor_page`), `/amendments` (`amendments_page`), `/bookmarks` (`bookmarks_page`), `/mock-exam` (`mock_exam_page`).
  - **APIs (10):** `/api/practice/generate`, `/api/practice/evaluate`, `/api/predictor/trends/<subject_code>`, `/api/predictor/ai-predict`, `/api/amendments/summarize`, `/api/mock-exam/generate`, `/api/bookmarks` (`POST`), `/api/bookmarks/<int:bookmark_id>` (`DELETE`), `/api/settings/api-key`, `/api/health`.
- **`config.py`** — Defines `SUBJECTS` (15 papers: `531–533`, `535–536`, `541–545`, `551–555`), `EXAM_SESSIONS_ORDER`, paths, and `.env` loader (`load_env_file()`).

### Core Modules (`core/`)
- **`core/db.py`** — SQLite (`data/cs_prep.db`, WAL mode) with tables:
  - `questions` + `questions_fts` (FTS5 virtual table + `questions_ai`/`questions_ad` triggers)
  - `knowledge_chunks` + `chunks_fts` (FTS5 virtual table + `chunks_ai`/`chunks_ad` triggers)
  - `practice_history`
  - `ingestion_log`
  - `bookmarks`
- **`core/pdf_parser.py`** — Parses Guideline Answers PDFs, standalone PYQs, ICSI Modules, and Dec 2026 Amendment Supplements; classifies `question_type`, extracts `marks`, and tags `topics_json`.
- **`core/rag.py`** — FTS5 `bm25` search (`search_questions`, `search_knowledge`, `get_rag_context`) with simple `OR`-joined token queries (no synonym expansion).
- **`core/predictor.py`** — `analyze_subject_trends(subject_code)` computes 5-cycle recency-weighted, marks-weighted, rotation-gap, and amendment-boosted topic probabilities + `Study ROI` from `practice_history`.
- **`core/ai_engine.py`** — `google-genai` client (`gemini-2.5-flash` / `gemini-2.5-pro`) for `generate_practice_question`, `evaluate_student_answer`, `predict_dec2026_questions`, `summarize_amendments`, and `generate_mock_paper`, with offline PYQ fallbacks.

### Templates & Static Assets
- **`templates/`** — `base.html` (sticky sidebar, Light/Dark toggle, Gemini key modal), `dashboard.html`, `predictor.html` (Chart.js + Topic Matrix), `practice.html` (Generator + Answer Pad + Evaluator), `mock_exam.html` (3-hour timer + 100-mark paper), `pyq_explorer.html`, `amendments.html`, `bookmarks.html`.
- **`static/`** — `css/custom.css` (CSS variables for Light/Dark modes + `.markdown-body`), `js/app.js` (theme toggle, `marked.js` wrapper, bookmark helper, API key modal).

---

## 2. Database Inventory & Coverage Matrix

### Overall Totals
- **Total PYQs:** `501`
- **With Official ICSI Guideline Answers:** `392` (`78.2%`)
- **Without Guideline Answers:** `109` (`21.8%`)
- **Total Knowledge Chunks:** `6,460` (`6,012` module chunks + `448` Dec 2026 amendment chunks)
- **Exam Cycles Indexed:** `June 2024`, `December 2024`, `June 2025`, `December 2025`, `June 2026`

### Subject × Coverage Matrix

| Code | Short | Group | PYQs | Guideline Ans | Module Chunks | Amend Chunks | Cycle Breakdown `Total(Ans)` [J24 / D24 / J25 / D25 / J26] | Grounding Status |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | :--- |
| **531** | ESG | G1 | 54 | 54 | 2,340 | 152 | `12(12) / 12(12) / 6(6) / 12(12) / 12(12)` | Strong (note: 12 Qs/paper anomaly) |
| **532** | DPA | G1 | 19 | 8 | **0*** | 86 | `0(0) / 5(0) / 8(8) / 6(0) / 0(0)` | **WEAK** (<20 PYQs, 0* module chunks) |
| **533** | CMADD | G1 | 30 | 30 | **0*** | 47 | `6(6) / 6(6) / 6(6) / 6(6) / 6(6)` | **WEAK** (0* module chunks) |
| **535** | SMCF | G2 | 76 | 76 | 0 | 76 | `18(18) / 16(16) / 6(6) / 18(18) / 18(18)` | **WEAK** (0 module chunks; inflated Q count) |
| **536** | CRVI | G2 | 20 | 6 | 0 | 87 | `0(0) / 8(0) / 6(6) / 6(0) / 0(0)` | **WEAK** (0 module chunks, only 6 ans) |
| **541** | CSRSG | G1 E1 | 53 | 53 | 0 | 0 | `12(12) / 5(5) / 12(12) / 12(12) / 12(12)` | **WEAK** (0 module/amendment chunks) |
| **542** | IFA | G1 E1 | 26 | **0** | 0 | 0 | `6(0) / 6(0) / 8(0) / 6(0) / 0(0)` | **WEAK** (0 answers, 0 modules) |
| **543** | IPRLP | G1 E1 | 55 | 55 | 0 | 0 | `4(4) / 14(14) / 3(3) / 14(14) / 20(20)` | **WEAK** (0 modules/amendments) |
| **544** | AIDACS | G1 E1 | 17 | 8 | 0 | 0 | `5(4) / 4(0) / 4(4) / 4(0) / 0(0)` | **WEAK** (<20 PYQs, 0 modules) |
| **545** | ADTLP | G1 E1 | 6 | **0** | 0 | 0 | `0(0) / 0(0) / 0(0) / 6(0) / 0(0)` | **CRITICAL** (6 PYQs, 0 ans, 0 modules) |
| **551** | AMC | G2 E2 | 18 | 6 | 0 | 0 | `0(0) / 6(0) / 6(6) / 6(0) / 0(0)` | **WEAK** (<20 PYQs, 0 modules) |
| **552** | GSTCTP | G2 E2 | 81 | 81 | 0 | 0 | `19(19) / 16(16) / 10(10) / 16(16) / 20(20)` | **WEAK** (0 modules/amendments) |
| **553** | LLP | G2 E2 | 16 | **0** | 0 | 0 | `4(0) / 4(0) / 4(0) / 4(0) / 0(0)` | **WEAK** (<20 PYQs, 0 ans, 0 modules) |
| **554** | BILP | G2 E2 | 18 | 6 | 0 | 0 | `0(0) / 6(0) / 6(6) / 6(0) / 0(0)` | **WEAK** (<20 PYQs, 0 modules) |
| **555** | INBLP | G2 E2 | 12 | 9 | 0 | 0 | `0(0) / 4(1) / 4(4) / 4(4) / 0(0)` | **WEAK** (<20 PYQs, 0 modules) |
| **`GEN`** | *(orphan)* | — | 0 | 0 | **3,672** | 0 | — | **BUG:** `532` & `533` modules misfiled here! |

*\*Note: `532 (DPA)` and `533 (CMADD)` actually have full ICSI Modules in `material/`, totaling `3,672` chunks, but `resolve_subject_code()` failed to match underscores in their filenames and filed all `3,672` chunks under `subject_code='GEN'`.*

---

## 3. Group 1 / Group 2 Paper Code Verification (`config.py`)

Verified directly against `source_file` (`Group 1.pdf` vs `Group 2.pdf`) and the `CONTENTS` page of `June 2026 Group 1.pdf`:
- **Group 1:**
  - Core Papers: `531` (ESG), `532` (DPA), `533` (CMADD)
  - Paper 4 (Elective 1 — Open Book): `541` (CSRSG), `542` (IFA), `543` (IPRLP), `544` (AIDACS), `545` (ADTLP), and **`4.6 IFSCA - Regulations, Listing and Compliances`** (present in `June 2026 Group 1.pdf` pp. 230–261, **missing from `config.py`**; exact 3-digit code `546` is inferred from sequence and not printed on the Contents page — flagged as ambiguity to verify before adding).
- **Group 2:**
  - Core Papers: `535` (SMCF), `536` (CRVI)
  - Paper 7 (Elective 2 — Open Book): `551` (AMC), `552` (GSTCTP), `553` (LLP), `554` (BILP), `555` (INBLP).
- **Why docs looked overlapping:** Prose in `USER_GUIDE.md` wrote `Group 1 (531–545)` and `Group 2 (535–555)` as numeric ranges, which made `535–536` appear inside `531–545`. In `config.py`, `SUBJECTS` itself assigns `group` correctly, except `546 (IFSCA)` is missing.

---

## 4. Extracted PYQ Paper Structure per Subject

From the stored `questions` rows (and noting parser distortion where noted):

| Code | Short | Avg Qs / Paper | Case-Study Share | Typical Sub-Parts & Marks Pattern | Notes / Anomalies |
| :--- | :--- | ---: | ---: | :--- | :--- |
| **531** | ESG | 10.8 *(raw)* / **6** *(real)* | 18% | 6 main Qs (`Q1–Q6`), 100 marks total; 15–25 marks/Q with `(a)–(d)` | Parser double-counted/leaked `532 DPA` questions into `531` in 4 of 5 cycles (`12` Qs instead of `6`). |
| **532** | DPA | **6** (real) | 13% | 6 Qs (`Q1–Q6`), 100 marks total (Jun '25: 8 parsed) | Missing from `J24`, `D24` answers, and `J26` due to `resolve_subject_code` header mismatch in Group 1 PDFs. |
| **533** | CMADD | **6.0** | 23% | 6 Qs (`Q1–Q6`), ~100 marks (15–20 marks/Q, 3–4 sub-parts) | Cleanest 6-Q structure across all 5 cycles. |
| **535** | SMCF | 15.2 *(raw)* / **6** *(real)* | 12% | 6 Qs (`Q1–Q6`), 100 marks total | **Parser bug:** `536 CRVI` & `551` pages leaked into `535` (`16–18` Qs/session, `214–320` marks). |
| **536** | CRVI | **6** (real) | 17% | 6 Qs (`Q1–Q6`), 100 marks (Jun '25: `20+20+10+10+20+20`) | Missing from `J24`, `D24` answers, and `J26` due to Group 2 header tracking bug. |
| **541** | CSRSG | 10.6 *(raw)* | 15% | 6 Qs (`Q1–Q6`), Open Book | Leaked `542 IFA` questions into `541` (`12` Qs/session). |
| **542** | IFA | **6.5** | 12% | 6 Qs (`Q1–Q6`), Open Book | 0 Guideline Answers linked (leaked into `541`). |
| **543** | IPRLP | 11.0 *(raw)* | 15% | 4 Qs (`J24/J25`: 25m each) / 6 Qs | Leaked `544`/`545`/`546` questions (`14–20` Qs in D24/D25/J26). |
| **544** | AIDACS | **4.2** | 11% | 4 Qs × 25 marks = 100 marks (Open Book) | `J24` & `J25` have answers; `D24/D25` standalone only. |
| **545** | ADTLP | **6.0** | 0% | 6 Qs, Open Book | Only `Dec 2025` standalone PYQ parsed. |
| **551** | AMC | **6.0** | 22% | 6 Qs (`25+15+15+15+15+15` in Jun '25), Open Book | Missing `J24` & `J26` (leaked into `535`/`552`). |
| **552** | GSTCTP | 16.2 *(raw)* | 9% | Open Book | **Parser bug:** Absorbed `553/554/555` (`16–20` Qs, `232–397` marks). |
| **553** | LLP | **4.0** | 12% | 4 Qs × 25 marks = 100 marks, Open Book | 0 Guideline Answers linked (absorbed into `552`). |
| **554** | BILP | **6.0** | 6% | 6 Qs, Open Book | Only `Jun 2025` has Guideline Answers. |
| **555** | INBLP | **4.0** | 8% | 4 Qs × 25 marks = 100 marks, Open Book | `D24`, `J25`, `D25` parsed; `J26` absorbed into `552`. |

---

## 5. Bugs, Risks, and Dead Code Identified

### Critical Bugs
1. **`3,672` Module Chunks Misfiled as `GEN` (`core/pdf_parser.py`):** `resolve_subject_code()` does not normalize underscores (`_`) to spaces, so `Compliance_Management_Audit_Due_Diligence.pdf` (`533`) and `Drafting_Pleadings_Appearances_...pdf` (`532`) fell back to `GEN`. Neither `532` nor `533` gets module RAG results.
2. **Guideline Answer Subject-Boundary Leakage (`core/pdf_parser.py`):** `parse_guideline_answers_pdf()` relies on `PP – <SUBJ> – <DATE>` page headers. When a subject's header varies or is absent on a transition page, `current_code` stays sticky on the previous subject (`531`, `535`, `541`, `543`, `552`), inflating their question counts (`12–20` Qs) and starving `532`, `536`, `542`, `544`, `545`, `551`, `553`, `554`, `555` of their official answers.
3. **Marks Extraction Inflation (`core/pdf_parser.py`):** `extract_marks()` sums *all* `(N marks)` occurrences in a block, even when `(5 marks each)` or nested sub-total lines exist, producing totals like `30–40` marks for a single question or `0` when marks use `[5]` / `5 Marks` without parentheses.
4. **Missing `4.6 IFSCA` (`546`) in `config.py`:** Present in `June 2026 Group 1.pdf`, unmapped in `SUBJECTS`.

### Security & Reliability Risks
5. **XSS via Unsanitized AI Markdown (`static/js/app.js`, templates):** `marked.parse(mdText)` renders raw HTML returned by Gemini directly into `innerHTML` without DOMPurify or HTML escaping.
6. **No Gemini Timeout / Retry / Backoff (`core/ai_engine.py`):** `_call_gemini()` has no request timeout, no exponential backoff on `429`/`5xx`, and no prompt-response cache.
7. **Unverified Legal Citations:** AI-generated questions, answers, and evaluations can cite non-existent or wrong Section/Regulation/SS numbers without verification against the corpus.
8. **Weak FTS5 Recall (`core/rag.py`):** No synonym expansion (`Sec.` vs `Section`, `LODR` vs `Listing Regulations`, `MR-3` vs `Secretarial Audit`), so relevant chunks are missed.
9. **Mock Paper Structure Hardcoded:** `generate_mock_paper()` asks for `6` questions for every subject, even `4 x 25` Open Book electives (`544`, `553`, `555`).

### Dead Code / Unused Symbols
10. `core/ai_engine.py`: `_call_gemini(..., model_override="")` parameter is defined but never passed by any caller.
11. `core/predictor.py`: `session_type_matrix` is computed and returned in `analyze_subject_trends()` but never rendered in `predictor.html` or consumed by any API caller.
12. `core/db.py`: `clear_all_ingested_data()` exists for full rebuilds; no incremental/additive migration runner exists yet.
13. `templates/base.html`: `selected_topic` / `practice_history` in `dashboard.html` lacks interactive drill-down; `USER_GUIDE.md` still has the overlapping `531–545` / `535–555` range wording.
