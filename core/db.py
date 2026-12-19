import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import date
from config import DATA_DIR, DB_PATH


def get_connection():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                subject_short TEXT NOT NULL,
                session TEXT NOT NULL,
                year INTEGER NOT NULL,
                exam_month TEXT NOT NULL,
                question_num TEXT NOT NULL,
                part TEXT DEFAULT '',
                marks INTEGER DEFAULT 0,
                question_type TEXT DEFAULT 'Analytical',
                topics_json TEXT DEFAULT '[]',
                question_text TEXT NOT NULL,
                answer_text TEXT DEFAULT '',
                source_file TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS questions_fts USING fts5(
                subject_code,
                subject_short,
                session,
                question_text,
                answer_text,
                topics_json,
                content='questions',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS questions_ai AFTER INSERT ON questions BEGIN
                INSERT INTO questions_fts(rowid, subject_code, subject_short, session, question_text, answer_text, topics_json)
                VALUES (new.id, new.subject_code, new.subject_short, new.session, new.question_text, new.answer_text, new.topics_json);
            END;

            CREATE TRIGGER IF NOT EXISTS questions_ad AFTER DELETE ON questions BEGIN
                INSERT INTO questions_fts(questions_fts, rowid, subject_code, subject_short, session, question_text, answer_text, topics_json)
                VALUES ('delete', old.id, old.subject_code, old.subject_short, old.session, old.question_text, old.answer_text, old.topics_json);
            END;

            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_type TEXT NOT NULL,
                subject_code TEXT NOT NULL,
                subject_short TEXT NOT NULL,
                title TEXT NOT NULL,
                page_num INTEGER DEFAULT 0,
                chunk_index INTEGER DEFAULT 0,
                content TEXT NOT NULL,
                source_file TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                doc_type,
                subject_code,
                subject_short,
                title,
                content,
                content='knowledge_chunks',
                content_rowid='id'
            );

            CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON knowledge_chunks BEGIN
                INSERT INTO chunks_fts(rowid, doc_type, subject_code, subject_short, title, content)
                VALUES (new.id, new.doc_type, new.subject_code, new.subject_short, new.title, new.content);
            END;

            DROP TRIGGER IF EXISTS chunks_ad;
            CREATE TRIGGER chunks_ad AFTER DELETE ON knowledge_chunks BEGIN
                INSERT INTO chunks_fts(chunks_fts, rowid, doc_type, subject_code, subject_short, title, content)
                VALUES ('delete', old.id, old.doc_type, old.subject_code, old.subject_short, old.title, old.content);
            END;

            CREATE TABLE IF NOT EXISTS practice_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                topic TEXT DEFAULT '',
                question_type TEXT DEFAULT '',
                prompt_question TEXT NOT NULL,
                user_answer TEXT DEFAULT '',
                ai_feedback TEXT DEFAULT '',
                score_estimate TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ingestion_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_path TEXT UNIQUE NOT NULL,
                doc_type TEXT NOT NULL,
                items_count INTEGER DEFAULT 0,
                ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                title TEXT NOT NULL,
                source_tag TEXT DEFAULT '',
                question_text TEXT NOT NULL,
                answer_text TEXT DEFAULT '',
                note TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS question_rubrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_hash TEXT UNIQUE NOT NULL,
                subject_code TEXT NOT NULL,
                question_type TEXT DEFAULT '',
                total_marks REAL NOT NULL,
                rubric_json TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS syllabus_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                topic TEXT NOT NULL,
                completed INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(subject_code, topic)
            );

            CREATE TABLE IF NOT EXISTS study_plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_date TEXT NOT NULL,
                phase_label TEXT NOT NULL,
                subject_code TEXT NOT NULL,
                task_text TEXT NOT NULL,
                hours REAL DEFAULT 1.0,
                completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS flashcards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_code TEXT NOT NULL,
                front TEXT NOT NULL,
                back TEXT NOT NULL,
                source_tag TEXT DEFAULT '',
                citation_status TEXT DEFAULT 'IN_CORPUS',
                ease_factor REAL DEFAULT 2.5,
                interval_days INTEGER DEFAULT 1,
                repetitions INTEGER DEFAULT 0,
                next_review_date TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ai_cache (
                cache_key TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                response_text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'New Chat',
                subject_code TEXT DEFAULT NULL,
                mode TEXT NOT NULL DEFAULT 'Explain',
                topic_tag TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                sources_json TEXT DEFAULT '[]',
                citations_json TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                feedback TEXT DEFAULT NULL,
                feedback_reason TEXT DEFAULT '',
                FOREIGN KEY(session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS exam_strategy_docs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL
            );

            -- Rishi AI & Data Engineering Workspace Tables (isolated from CS Prep)
            CREATE TABLE IF NOT EXISTS rishi_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                domain TEXT NOT NULL,
                exp_band TEXT NOT NULL,
                company_tag TEXT NOT NULL,
                q_type TEXT NOT NULL,
                title TEXT NOT NULL,
                prompt TEXT NOT NULL,
                hints_json TEXT DEFAULT '[]',
                solution TEXT NOT NULL,
                followup_traps TEXT DEFAULT '',
                starter_code TEXT DEFAULT '',
                test_cases_json TEXT DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS rishi_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_slug TEXT DEFAULT '',
                domain TEXT NOT NULL,
                exp_band TEXT NOT NULL,
                title TEXT NOT NULL,
                submission TEXT NOT NULL,
                score REAL DEFAULT 0.0,
                max_score REAL DEFAULT 10.0,
                rubric_json TEXT DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS rishi_flashcards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL,
                exp_band TEXT NOT NULL,
                front TEXT NOT NULL,
                back TEXT NOT NULL,
                ease_factor REAL DEFAULT 2.5,
                interval_days INTEGER DEFAULT 1,
                repetitions INTEGER DEFAULT 0,
                next_review_date TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS rishi_chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'Tech Mentor Chat',
                exp_band TEXT NOT NULL DEFAULT '2-4',
                domain TEXT DEFAULT 'All',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS rishi_chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(session_id) REFERENCES rishi_chat_sessions(id) ON DELETE CASCADE
            );
            """
        )

        # Seed curated ICSI exam-strategy docs idempotently (Phase 4)
        strategy_seed = [
            ("question_selection", "Question Selection & 15-Minute Reading Time",
             "Use the first 15 minutes to scan all 6 questions (or 4x25m in Open-Book Electives). Mark internal choices immediately. Start with your strongest 15-20 mark question to build momentum and neat handwriting, while reserving exact time blocks for drafting/case studies."),
            ("time_pacing_1_8", "Time Pacing (~1.8 Minutes Per Mark)",
             "Total 180 minutes / 100 marks = 1.8 minutes per mark. Budget: 5-mark sub-part = 9 min; 15-mark question = 27 min; 20-mark question = 36 min; 25-mark Open-Book question = 45 min. Keep 10 minutes at the end to underline Section/Regulation numbers and check question numbers."),
            ("case_study_approach", "ICSI Case-Study Writing Structure",
             "Follow the 5-step ICSI examiner structure: (1) Facts (2-3 lines), (2) Issue for Consideration, (3) Relevant Legal Provisions (exact Section/Rule/SEBI Reg/SS-1/SS-2), (4) Application ('In the instant case...'), (5) Conclusion / Advice to the Board."),
            ("presentation_tips", "ICSI Presentation & CA-to-CS Tips",
             "Unlike CA papers where brief working notes suffice, CS examiners award marks for exact statutory phrasing, Secretarial Standards (SS-1/SS-2) paragraph citations, Form numbers (MR-3, MGT-7, DIR-12), and structured conveyancing clauses. Use numbered points (1 mark per point) and underline key citations."),
            ("last_night_exam_day_checklist", "Last-Night & Exam-Day Checklist",
             "Last night: Revise only your Bookmarks Pack, Dec 2026 Amendment alerts, and SM-2 Flashcards—avoid starting brand-new chapters. Sleep 7 hours. Exam day: Carry Admit Card, ICSI Student ID, 2 black/blue pens, and for Open-Book Electives (541-545, 551-555), carry tabbed Bare Acts and your index sheet."),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO exam_strategy_docs (slug, title, content) VALUES (?, ?, ?)",
            strategy_seed,
        )

        # Idempotent additive column migrations
        cols = {r[1] for r in conn.execute("PRAGMA table_info(practice_history)").fetchall()}
        if "rubric_result_json" not in cols:
            conn.execute("ALTER TABLE practice_history ADD COLUMN rubric_result_json TEXT DEFAULT '';")

        # Non-destructive fix for misfiled GEN module chunks (Phase 3)
        gen_count = conn.execute(
            "SELECT COUNT(*) FROM knowledge_chunks WHERE subject_code = 'GEN'"
        ).fetchone()[0]
        if gen_count > 0:
            conn.execute(
                "UPDATE knowledge_chunks SET subject_code='532', subject_short='DPA' "
                "WHERE subject_code='GEN' AND LOWER(source_file) LIKE '%drafting%'"
            )
            conn.execute(
                "UPDATE knowledge_chunks SET subject_code='533', subject_short='CMADD' "
                "WHERE subject_code='GEN' AND LOWER(source_file) LIKE '%compliance%'"
            )
            conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild');")

    ensure_daily_backup(keep=7)


def ensure_daily_backup(keep: int = 7):
    """Create one daily backup of cs_prep.db and keep the last `keep` daily backups."""
    if not os.path.exists(DB_PATH):
        return
    backup_dir = os.path.join(DATA_DIR, "backups")
    os.makedirs(backup_dir, exist_ok=True)
    today_tag = date.today().strftime("%Y%m%d")
    dest = os.path.join(backup_dir, f"cs_prep_daily_{today_tag}.db")
    if not os.path.exists(dest):
        try:
            shutil.copy2(DB_PATH, dest)
        except Exception:
            return
    daily_files = sorted(
        f for f in os.listdir(backup_dir)
        if f.startswith("cs_prep_daily_") and f.endswith(".db")
    )
    while len(daily_files) > keep:
        oldest = daily_files.pop(0)
        try:
            os.remove(os.path.join(backup_dir, oldest))
        except Exception:
            pass


def clear_all_ingested_data():
    with db_session() as conn:
        conn.execute("DELETE FROM questions;")
        conn.execute("DELETE FROM knowledge_chunks;")
        conn.execute("DELETE FROM ingestion_log;")
        conn.execute("INSERT INTO questions_fts(questions_fts) VALUES('rebuild');")
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild');")


def get_corpus_stats():
    if not os.path.exists(DB_PATH):
        return {
            "total_questions": 0,
            "questions_with_answers": 0,
            "total_chunks": 0,
            "module_chunks": 0,
            "amendment_chunks": 0,
            "files_ingested": 0,
            "sessions": [],
            "subjects_count": 0,
        }
    with db_session() as conn:
        tq = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        tqa = conn.execute("SELECT COUNT(*) FROM questions WHERE LENGTH(TRIM(answer_text)) > 20").fetchone()[0]
        tc = conn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0]
        mc = conn.execute("SELECT COUNT(*) FROM knowledge_chunks WHERE doc_type='module'").fetchone()[0]
        ac = conn.execute("SELECT COUNT(*) FROM knowledge_chunks WHERE doc_type='amendment'").fetchone()[0]
        fi = conn.execute("SELECT COUNT(*) FROM ingestion_log").fetchone()[0]
        sess = [r[0] for r in conn.execute("SELECT DISTINCT session FROM questions ORDER BY year, exam_month").fetchall()]
        sc = conn.execute("SELECT COUNT(DISTINCT subject_code) FROM questions").fetchone()[0]
    return {
        "total_questions": tq,
        "questions_with_answers": tqa,
        "total_chunks": tc,
        "module_chunks": mc,
        "amendment_chunks": ac,
        "files_ingested": fi,
        "sessions": sess,
        "subjects_count": sc,
    }
