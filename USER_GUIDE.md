# CS Professional AI Prep (December 2026) — User & Architecture Guide

Welcome to **CS Prof. AI**, an AI-powered exam preparation platform built specifically for a **CA student appearing for the ICSI CS Professional Programme (Syllabus 2022) — December 2026 Examination**.

Unlike generic chatbots, every question, answer evaluation, and prediction in this application is grounded in your local ICSI corpus stored in `data/cs_prep.db` (indexed via SQLite FTS5):
- **501 Past Year Questions** across **15 subjects** (Group 1 & Group 2 core + electives) spanning **5 exam cycles** (*June 2024, December 2024, June 2025, December 2025, June 2026*), including **392 official ICSI Guideline Answers**.
- **6,012 ICSI Study Module chunks** (`531 ESG`, `532 DPA`, `533 CMADD`).
- **448 December 2026 Amendment Supplement chunks** (`ESG`, `DPA`, `CMADD`, `SMCF`, `CRVI` — legislative & regulatory updates up to **31st May 2026**).

---

## Tab-by-Tab Breakdown

### 1. Dashboard (`/`)
* **What it does:** Your central Exam Command Center. Displays corpus statistics, all **Group 1** (`531`–`545`) and **Group 2** (`535`–`555`) subjects, recent practice evaluations, and quick links to **Predict**, **Practice**, or browse **PYQs** for any paper.
* **How it works:** Queries `data/cs_prep.db` for indexed question counts, module/amendment coverage, and your latest rows from `practice_history`, paired with subject metadata in `config.py`.
* **How it benefits you (CA-to-CS Bridge):** Each subject card highlights **CA Overlap** (e.g., *Very High* for `535 SMCF` and `552 GSTCTP`; *Low* for `532 DPA`) and gives targeted transition advice—helping you save time where CA knowledge already applies and focus immediately on ICSI-specific areas like *Secretarial Standards (SS-1/SS-2)*, *BRSR Core*, *Deed Drafting*, and *Form MR-3*.

---

### 2. Dec 2026 Predictor (`/predictor`)
* **What it does:** Predicts high-probability topics, expected question formats, and probable exam questions for **December 2026** for any selected subject.
* **How it works:**
  1. **5-Cycle Statistical & Marks-Weighted Engine (`core/predictor.py`):** Scans past papers from June 2024 to June 2026, applying higher weights to recent sessions (`0.65` → `1.45`) and higher-mark questions, plus a **rotation-gap bonus** for topics skipped in June 2026.
  2. **Amendment Cross-Referencing:** Checks whether each topic appears in the **December 2026 Amendment Supplements** and applies an amendment boost (since ICSI frequently tests updates from the 1-year window ending May 2026).
  3. **Study ROI Column:** Cross-checks each topic's probability against your scores in `practice_history` to label topics as **Revise Now**, **High ROI (Unpracticed)**, **Moderate**, or **Strong**.
  4. **AI Probable Questions (`POST /api/predictor/ai-predict`):** Sends the statistical trend matrix + retrieved module/amendment excerpts to Gemini to author the **Top 5 Probable Questions for December 2026** with rationale and key sections to cite.
* **How it benefits you:** Eliminates guesswork in the final weeks before the exam—showing both *what* is most likely to be asked, *what format* (`Case Study`, `Drafting`, `Practical`, `Analytical`) to expect, and *which high-probability topics you haven't mastered yet*.

---

### 3. AI Practice Studio (`/practice`)
* **What it does:** Generates custom, exam-grade practice questions by **Subject**, **Topic**, **Question Type**, and **Difficulty**, and evaluates your written answers like an ICSI Examiner.
* **How it works:**
  1. **Grounded Question Generation (`POST /api/practice/generate`):** Uses SQLite FTS5 (`core/rag.py`) to pull the most relevant December 2026 Amendment chunks, ICSI Study Module excerpts, and Past Year Questions for your chosen topic, then prompts Gemini (`core/ai_engine.py`) to craft a realistic scenario/drafting/practical question with a **Model Guideline Answer** and **CA-to-CS Examiner Tips**.
  2. **Answer Writing Pad & Examiner Evaluation (`POST /api/practice/evaluate`):** Compares your written answer against the Model Guideline Answer and returns an **Estimated Score**, **Verdict**, **Strengths**, **Missing Statutory Points** (sections, regulations, Secretarial Standards), and a **CA → CS Presentation Tip**, saving every attempt to `practice_history`.
* **How it benefits you:** CA students often lose marks in CS exams not from lack of conceptual knowledge, but from missing **ICSI-style legal structure** (citing *Secretarial Standards*, *SEBI LODR Regulations*, or specific *Conveyancing clauses*). Immediate examiner feedback trains you to write high-scoring ICSI answers.

---

### 4. 100-Mark Mock Exam (`/mock-exam`)
* **What it does:** Generates a complete **6-Question, 100-Mark December 2026 Predicted Mock Paper** with a built-in **3-Hour Countdown Timer**, collapsible marking keys, and print/PDF support.
* **How it works:** Calls `POST /api/mock-exam/generate`, which pulls the top 6 predicted topics and dominant question formats for the selected subject from `core/predictor.py`, retrieves grounded RAG context, and assembles a balanced 100-mark paper (falling back to a curated PYQ + trend paper if offline).
* **How it benefits you:** Lets you simulate real 3-hour December 2026 exam conditions under time pressure on the exact topics most likely to appear, or print the paper for handwritten practice.

---

### 5. PYQ & Guideline Bank (`/pyqs`)
* **What it does:** A fast, searchable archive of all **501 Past Year Questions** and **392 official ICSI Guideline Answers** from June 2024 to June 2026.
* **How it works:** Uses SQLite FTS5 (`questions_fts`) ranked by `bm25` to filter instantaneously by keyword (e.g., `Section 173`, `BRSR`, `CIRP`, `MR-3`), subject, and exam session. Each card displays marks, question type, matched topics, a collapsible **Official ICSI Guideline Answer**, and a **Bookmark** button.
* **How it benefits you:** Instead of opening dozens of separate PDFs, you can compare how ICSI frames and answers a specific section across 5 consecutive exam attempts in seconds.

---

### 6. Dec 2026 Amendments (`/amendments`)
* **What it does:** A dedicated browser and AI summarizer for the **5 December 2026 Amendment Supplements** (`531 ESG`, `532 DPA`, `533 CMADD`, `535 SMCF`, `536 CRVI`).
* **How it works:** Searches `knowledge_chunks` where `doc_type='amendment'` and lets you trigger **AI Revision Summary** (`POST /api/amendments/summarize`) to condense raw supplement pages into bulleted **Old Law vs. New Amendment + Exam Impact** notes.
* **How it benefits you:** Amendments up to 31st May 2026 are the highest-yield source of new case studies in December 2026 papers. You can revise an entire 70–110 page supplement in minutes.

---

### 7. Revision Bookmarks (`/bookmarks`)
* **What it does:** Stores any Past Year Question or AI-generated question you clicked **Bookmark** on, along with its Model/Guideline Answer.
* **How it works:** Persists saved items in the `bookmarks` table in SQLite (`POST /api/bookmarks` and `DELETE /api/bookmarks/<id>`), rendering answers in clean Markdown.
* **How it benefits you:** Builds a personalized **Last-Day Revision Pack** of tricky case studies, specimen deeds, and amended provisions to review right before entering the exam hall.

---

## Global Controls (Sidebar)
- **Light / Dark Mode Switch:** Toggle between **Dark Mode** (low-glare night cockpit) and **Light Mode** (clean paper-white reading mode for long study sessions). Your preference is saved automatically in `localStorage` and updates Chart.js graphs dynamically.
- **Configure Gemini Key:** Update your `GEMINI_API_KEY` and switch between `gemini-2.5-flash` (fast) and `gemini-2.5-pro` (deep legal reasoning) directly from the UI—saved locally to `.env`.

---

## Quick Launch
```powershell
python app.py
```
Open `http://127.0.0.1:5000` in your browser.
