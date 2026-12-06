import os
import sys
import time
from config import MATERIAL_DIR
from core.db import init_db, clear_all_ingested_data, db_session, get_corpus_stats
from core.pdf_parser import (
    parse_guideline_answers_pdf,
    parse_standalone_pyq_pdf,
    chunk_pdf_for_knowledge,
)


def discover_pdfs():
    guideline_pdfs = []
    pyq_pdfs = []
    module_pdfs = []
    amendment_pdfs = []

    for root, _, files in os.walk(MATERIAL_DIR):
        for f in sorted(files):
            if not f.lower().endswith(".pdf"):
                continue
            full = os.path.join(root, f)
            low_root = root.lower()
            low_name = f.lower()
            if "amendment" in low_root or "supplement" in low_name or "smcf-december-2026" in low_name:
                amendment_pdfs.append(full)
            elif "module" in low_root:
                module_pdfs.append(full)
            elif "group" in low_name:
                guideline_pdfs.append(full)
            else:
                pyq_pdfs.append(full)

    return guideline_pdfs, pyq_pdfs, module_pdfs, amendment_pdfs


def run_ingestion(rebuild: bool = True):
    t0 = time.time()
    init_db()
    if rebuild:
        clear_all_ingested_data()

    guideline_pdfs, pyq_pdfs, module_pdfs, amendment_pdfs = discover_pdfs()
    print(f"Discovered: {len(guideline_pdfs)} Guideline Answer PDFs, {len(pyq_pdfs)} Standalone PYQs, "
          f"{len(module_pdfs)} ICSI Modules, {len(amendment_pdfs)} Dec 2026 Amendment Supplements.")

    covered_subject_sessions = set()

    # 1. Parse Guideline Answers (Questions + Official Answers)
    with db_session() as conn:
        for pdf in guideline_pdfs:
            print(f"[Guideline] Parsing {os.path.basename(pdf)}...", flush=True)
            records = parse_guideline_answers_pdf(pdf)
            for r in records:
                conn.execute(
                    """INSERT INTO questions
                    (subject_code, subject_short, session, year, exam_month, question_num, part, marks,
                     question_type, topics_json, question_text, answer_text, source_file)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        r["subject_code"], r["subject_short"], r["session"], r["year"],
                        r["exam_month"], r["question_num"], r["part"], r["marks"],
                        r["question_type"], r["topics_json"], r["question_text"],
                        r["answer_text"], r["source_file"]
                    ),
                )
                covered_subject_sessions.add((r["subject_code"], r["session"]))
            conn.execute(
                "INSERT OR REPLACE INTO ingestion_log (file_path, doc_type, items_count) VALUES (?, ?, ?)",
                (pdf, "guideline_answers", len(records)),
            )
            print(f"  -> {len(records)} questions+answers extracted.")

        # 2. Parse Standalone PYQs only if not already covered by Guideline Answers
        for pdf in pyq_pdfs:
            records = parse_standalone_pyq_pdf(pdf)
            if not records:
                continue
            key = (records[0]["subject_code"], records[0]["session"])
            if key in covered_subject_sessions:
                continue
            print(f"[Standalone PYQ] Parsing {os.path.basename(pdf)}...", flush=True)
            for r in records:
                conn.execute(
                    """INSERT INTO questions
                    (subject_code, subject_short, session, year, exam_month, question_num, part, marks,
                     question_type, topics_json, question_text, answer_text, source_file)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        r["subject_code"], r["subject_short"], r["session"], r["year"],
                        r["exam_month"], r["question_num"], r["part"], r["marks"],
                        r["question_type"], r["topics_json"], r["question_text"],
                        r["answer_text"], r["source_file"]
                    ),
                )
            conn.execute(
                "INSERT OR REPLACE INTO ingestion_log (file_path, doc_type, items_count) VALUES (?, ?, ?)",
                (pdf, "pyq", len(records)),
            )
            print(f"  -> {len(records)} questions extracted.")

        # 3. Chunk Dec 2026 Amendment Supplements
        for pdf in amendment_pdfs:
            print(f"[Amendment Dec 2026] Chunking {os.path.basename(pdf)}...", flush=True)
            chunks = chunk_pdf_for_knowledge(pdf, doc_type="amendment")
            conn.executemany(
                """INSERT INTO knowledge_chunks
                (doc_type, subject_code, subject_short, title, page_num, chunk_index, content, source_file)
                VALUES (:doc_type, :subject_code, :subject_short, :title, :page_num, :chunk_index, :content, :source_file)""",
                chunks,
            )
            conn.execute(
                "INSERT OR REPLACE INTO ingestion_log (file_path, doc_type, items_count) VALUES (?, ?, ?)",
                (pdf, "amendment", len(chunks)),
            )
            print(f"  -> {len(chunks)} amendment chunks indexed.")

        # 4. Chunk ICSI Study Modules
        for pdf in module_pdfs:
            print(f"[ICSI Module] Chunking {os.path.basename(pdf)}...", flush=True)
            chunks = chunk_pdf_for_knowledge(pdf, doc_type="module")
            conn.executemany(
                """INSERT INTO knowledge_chunks
                (doc_type, subject_code, subject_short, title, page_num, chunk_index, content, source_file)
                VALUES (:doc_type, :subject_code, :subject_short, :title, :page_num, :chunk_index, :content, :source_file)""",
                chunks,
            )
            conn.execute(
                "INSERT OR REPLACE INTO ingestion_log (file_path, doc_type, items_count) VALUES (?, ?, ?)",
                (pdf, "module", len(chunks)),
            )
            print(f"  -> {len(chunks)} module chunks indexed.")

    stats = get_corpus_stats()
    elapsed = time.time() - t0
    print(f"\nIngestion complete in {elapsed:.1f}s!")
    print(stats)
    return stats


if __name__ == "__main__":
    rebuild = "--append" not in sys.argv
    run_ingestion(rebuild=rebuild)
