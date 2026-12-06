# CS Prof. AI — Quick User Manual (Dec 2026)

A simple guide to using **CS Prof. AI** to score higher in the **ICSI CS Professional (December 2026)** exams.

---

## 1. Quick Start
1. Open your terminal in this folder and run:
   ```powershell
   python app.py
   ```
2. Open your browser at **`http://127.0.0.1:5000`**.
3. *(Optional but recommended)* Click **Configure Gemini Key** (bottom-left sidebar) and paste your Google Gemini API key.
   * **Without a key:** Past papers, official answers, amendments, bookmarks, and topic stats still work.
   * **With a key:** Unlocks custom AI questions, point-by-point answer grading, 100-mark AI mock papers, and amendment summaries.
4. Click **Light Mode / Dark Mode** in the sidebar anytime for comfortable reading.

---

## 2. What Each Tab Does (In Simple Words)

### 💬 Ask CS Mentor (`/chat`)
* Your personal **24/7 ICSI Faculty & Examiner** chat assistant.
* **Choose a Mode:** `Explain`, `Case Study`, `Drafting`, `Quick Revision`, `Amendments`, `Exam Strategy`, or `Review My Answer` (which grades your answer using the point-by-point rubric right inside the chat!).
* **Slash Commands:** Type `/explain`, `/case`, `/draft`, `/section`, `/form`, `/amend`, `/plan`, `/quiz`, or `/compare` for instant structured help.
* **Ask Mentor Anywhere:** Click **Ask Mentor** on any PYQ, Amendment, Practice question, or Predicted topic to open `/chat` with that item pre-attached.
* **Action Buttons:** Under every reply, click **Sources** (to read the original ICSI page), **Bookmark**, **Make Flashcards**, **Regenerate**, or 👍/👎.

### 🏠 Dashboard (`/`)
* Shows all **Group 1** (`531, 532, 533` + Elective 1) and **Group 2** (`535, 536` + Elective 2) papers.
* Gives **CA → CS Tips** for each paper (what you already know from CA vs. what is unique to ICSI, like *Secretarial Standards* and *Drafting*).

### ✨ Dec 2026 Predictor (`/predictor`)
* Ranks topics into **Evergreen**, **Amendment-driven**, and **Cyclical/Other** based on 5 past exam cycles (`June 2024 – June 2026`) and May 2026 updates.
* **Remember:** Treat this as **revision priority, not a guarantee**.
* Tick the **Done** checkboxes to track your syllabus coverage so no chapter is skipped.
* Click **Generate AI Probable Questions** to see the top 5 likely questions and why they matter.

### ✍️ AI Practice Studio (`/practice`)
* Pick a **Subject**, **Topic**, **Question Type** (Case Study, Drafting, Practical, etc.), and **Difficulty**, then click **Generate Practice Question**.
* **Write your answer** in the box and click **Evaluate Like ICSI Examiner**.
* You get a **point-by-point marking table** (Green = full marks, Amber = partial, Red = missed), a **Score Range**, an **ICSI Structure Check** (e.g., Facts → Issue → Law → Application → Conclusion), and **Missing Statutory Points**.
* Click the **Source chips** below any question to read the exact ICSI Module or Amendment page it came from.

### ⏱️ 100-Mark Mock Exam (`/mock-exam`)
* Builds a realistic **100-mark paper** matching the real ICSI pattern for that subject (6 questions for core papers; 4×25 marks for case-study electives).
* Shows a **suggested time budget** (`~1.8 min per mark`), a **per-question timer**, and a **3-hour exam countdown**.
* Type your answers and click **Submit Paper for Rubric Grading** to get a full score report and weak topics list.

### 📚 PYQ & Guideline Bank (`/pyqs`)
* Search **501 Past Year Questions** and **392 Official ICSI Guideline Answers** by keyword (e.g. `Section 173`, `MR-3`, `BRSR`, `CIRP`).
* For questions marked **No official answer**, you can click **AI-drafted answer (unofficial)** for a study-aid draft.

### 📄 Dec 2026 Amendments (`/amendments`)
* Browse all **5 December 2026 Amendment Supplements** (updates up to 31 May 2026).
* Click **AI Revision Summary** for quick bullet-point notes, and check **Linked PYQs** under each chunk to see past questions on the same law.

### 🔖 Revision Bookmarks (`/bookmarks`)
* Save any tricky PYQ or AI question by clicking **Bookmark**.
* Export everything as **Markdown (`.md`)** or click **Print / Save PDF Pack** for last-day revision.

### 📅 Planner & Flashcards (`/study-hub`)
* **Weak-Topic Tracker:** Shows topics where your practice scores were low.
* **Last-Week Planner:** Enter your exam date and study hours/day to get a day-by-day checklist.
* **Flashcards (SM-2):** Auto-generate flashcards for sections, forms, and amendments. Rate each card (*Again / Hard / Good / Easy*) or **Export Anki CSV**.

---

## 3. How to Read Citation Badges (Very Important!)
Under AI answers, every Section, Rule, Regulation, Form, or Secretarial Standard gets a color badge:
* 🟢 **GREEN (`VERIFIED`)**: Found directly in the ICSI material used for this answer. Safe to rely on.
* 🟡 **AMBER (`IN_CORPUS`)**: Found elsewhere in your ICSI database.
* 🔴 **RED (`UNVERIFIED`)**: **Not found in your ICSI material** — always double-check in your official ICSI book before memorizing!

---

## 4. Simple Daily Routine for December 2026
1. **Morning:** Open **Dec 2026 Amendments** + **Predictor** → pick 1 *Amendment-driven* or *Revise Now* topic.
2. **Afternoon:** Practice 2–3 questions in **AI Practice Studio** → check the rubric table for missing sections/SS-1/SS-2 points.
3. **Evening:** Review due **Flashcards** on `/study-hub` and bookmark tough questions.
4. **Weekend:** Take one **100-Mark Mock Exam** with the 3-hour timer.

> *Note: Predictions and AI answers are study aids. Always verify against official ICSI study modules, amendment supplements, and ICSI announcements issued after 31 May 2026.*
