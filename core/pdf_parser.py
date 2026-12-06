import json
import os
import re
import pypdf
from config import SUBJECTS

# Map variations found in ICSI Guideline Answer headers & filenames to canonical subject codes
HEADER_ALIAS_TO_CODE = {
    "ESGPP": "531",
    "ESG&PP": "531",
    "ESG-P&P": "531",
    "ESG": "531",
    "ENVIRONMENTAL, SOCIAL AND GOVERNANCE": "531",
    "DPA": "532",
    "DPANS": "532",
    "DRAFTING, PLEADINGS": "532",
    "CMADD": "533",
    "CMA&DD": "533",
    "COMPLIANCE MANAGEMENT": "533",
    "SMCF": "535",
    "SM&CF": "535",
    "STRATEGIC MANAGEMENT": "535",
    "CRVI": "536",
    "CORPORATE RESTRUCTURING": "536",
    "CSRSG": "541",
    "CSR": "541",
    "CSR & SOCIAL": "541",
    "IFA": "542",
    "INTERNAL & FORENSIC": "542",
    "INTERNAL AND FORENSIC": "542",
    "IPRLP": "543",
    "IPR": "543",
    "INTELLECTUAL PROPERTY": "543",
    "AIDACS": "544",
    "ARTIFICIAL INTELLIGENCE": "544",
    "ADTLP": "545",
    "ADVANCED DIRECT TAX": "545",
    "AMC": "551",
    "ARBITRATION, MEDIATION": "551",
    "GSTCTP": "552",
    "GST": "552",
    "GOODS & SERVICES TAX": "552",
    "LLP": "553",
    "LABOUR LAWS": "553",
    "BILP": "554",
    "BANKING & INSURANCE": "554",
    "BANKING AND INSURANCE": "554",
    "INBLP": "555",
    "IBC": "555",
    "INSOLVENCY AND BANKRUPTCY": "555",
}


def resolve_subject_code(text_or_name: str) -> str | None:
    upper = re.sub(r"[_]+", " ", text_or_name).upper().strip()
    # Direct numeric code match
    m_code = re.search(r"\b(531|532|533|535|536|541|542|543|544|545|551|552|553|554|555)\b", upper)
    if m_code:
        return m_code.group(1)
    # Longest alias match first
    for alias in sorted(HEADER_ALIAS_TO_CODE.keys(), key=len, reverse=True):
        if alias in upper:
            return HEADER_ALIAS_TO_CODE[alias]
    return None


def parse_session_from_path(path_str: str) -> tuple[str, int, str]:
    fname = os.path.basename(path_str).upper()
    # Check filename first (avoids matching Drive export timestamps like 20261205 in parent dirs)
    year_m = re.search(r"(202[456])", fname)
    if not year_m:
        matches = re.findall(r"(?<!\d)(202[456])(?!\d)", path_str.upper())
        year = int(matches[-1]) if matches else 2025
    else:
        year = int(year_m.group(1))
    month = "December" if ("DEC" in fname) else "June"
    return f"{month} {year}", year, month


def classify_question_type(q_text: str, subject_code: str) -> str:
    low = q_text.lower()
    if any(k in low for k in ["draft a ", "draft an ", "draft the ", "specimen", "prepare a notice", "board resolution", "special resolution", "deed of", "plaint", "writ petition", "affidavit", "memorandum of appeal"]):
        return "Drafting / Specimen"
    if any(k in low for k in ["calculate", "compute", "balance sheet", "ebitda", "npv", "wacc", "irr", "swap ratio", "exchange ratio", "valuation of", "₹", "rs.", "crore", "lakh"]) and re.search(r"\d+", low):
        return "Practical / Computation"
    if any(k in low for k in ["ltd.", "limited", "case study", "facts of the case", "based on the above", "in the light of the above", "mr.", "ms.", "company secretary", "board of directors decided", "advise the board", "advise"]):
        return "Case Study"
    if any(k in low for k in ["write short notes", "short note", "distinguish between", "differentiate between", "state with reasons"]):
        return "Short Note / Distinguish"
    return "Analytical / Compliance"


def extract_marks(q_text: str) -> int:
    # Match patterns like (5 marks), (5 marks each), [5 marks], (4+4=8 marks)
    matches = re.findall(r"\((\d+)\s*marks?\)", q_text, flags=re.IGNORECASE)
    if matches:
        return sum(int(m) for m in matches)
    m_each = re.search(r"\((\d+)\s*marks?\s*each\)", q_text, flags=re.IGNORECASE)
    if m_each:
        per = int(m_each.group(1))
        parts = len(re.findall(r"\n\s*\([a-f]\)", q_text))
        return per * max(parts, 1)
    m_total = re.search(r"\[(\d+)\s*marks?\]", q_text, flags=re.IGNORECASE)
    if m_total:
        return int(m_total.group(1))
    return 0


def match_topics(text: str, subject_code: str) -> list[str]:
    subj = SUBJECTS.get(subject_code)
    if not subj:
        return []
    low = text.lower()
    matched = []
    for topic in subj["key_topics"]:
        # Extract meaningful keywords (>3 chars) from topic title
        words = [w.strip("(),&/-").lower() for w in topic.split() if len(w.strip("(),&/-")) > 3]
        hits = sum(1 for w in words if w in low)
        if hits >= 2 or (len(words) <= 2 and hits >= 1):
            matched.append(topic)
    if not matched and subj["key_topics"]:
        # Fallback: single strongest keyword
        for topic in subj["key_topics"]:
            words = [w.strip("(),&/-").lower() for w in topic.split() if len(w.strip("(),&/-")) > 4]
            if any(w in low for w in words):
                matched.append(topic)
                break
    return matched[:4]


def clean_page_text(text: str) -> str:
    # Remove noisy running headers like "PP – ESG-P&P – June 2026" and standalone page numbers
    lines = text.splitlines()
    cleaned = []
    for line in lines:
        s = line.strip()
        if re.match(r"^PP\s*[–-]\s*.+?\s*[–-]\s*(June|December)\s+202\d$", s, re.IGNORECASE):
            continue
        if re.match(r"^\d{1,3}$", s):
            continue
        if re.match(r"^[12]/202\d/[A-Z&/]+\s*(P\.T\.O\.|Contd\..*)$", s, re.IGNORECASE):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def parse_guideline_answers_pdf(pdf_path: str) -> list[dict]:
    """Parse an ICSI Guideline Answers PDF into structured Question + Answer records."""
    session, year, exam_month = parse_session_from_path(pdf_path)
    reader = pypdf.PdfReader(pdf_path)

    # Group pages by subject using the running header "PP – <SUBJECT> – <SESSION>"
    subject_pages: dict[str, list[str]] = {}
    current_code = None

    for idx, page in enumerate(reader.pages):
        raw = page.extract_text() or ""
        if idx < 2 and ("GUIDELINE ANSWERS" in raw.upper() or "CONTENTS" in raw.upper()):
            continue

        # Detect subject header on page
        header_m = re.search(r"PP\s*[–-]\s*([A-Za-z0-9&\-\s]+?)\s*[–-]\s*(June|December)\s+202\d", raw, re.IGNORECASE)
        if header_m:
            code = resolve_subject_code(header_m.group(1))
            if code:
                current_code = code
        else:
            # Fallback: check for "GROUP X PAPER Y" or subject name at top of page
            top_block = "\n".join(raw.splitlines()[:6])
            if "PAPER" in top_block.upper() or "ELECTIVE" in top_block.upper():
                code = resolve_subject_code(top_block)
                if code:
                    current_code = code

        if current_code:
            subject_pages.setdefault(current_code, []).append(clean_page_text(raw))

    records = []
    for code, pages in subject_pages.items():
        if code not in SUBJECTS:
            continue
        full_text = "\n".join(pages)
        subj_short = SUBJECTS[code]["short"]

        # Split into Question blocks and Answer blocks
        # Pattern: "Question 1" ... "Answer 1" or "Answer 1(a)"
        q_splits = re.split(r"(?=\n\s*Question\s+\d+\b)", "\n" + full_text)
        for block in q_splits:
            qm = re.match(r"\s*Question\s+(\d+)\b(.*)", block, re.DOTALL)
            if not qm:
                continue
            q_num = qm.group(1)
            body = qm.group(2).strip()

            # Split question text from answer text at first "Answer <q_num>"
            ans_pat = re.compile(rf"\n\s*Answer\s+{re.escape(q_num)}(?:\s*\([a-z0-9]+\))?\b", re.IGNORECASE)
            ans_m = ans_pat.search("\n" + body)
            if ans_m:
                q_text = body[:ans_m.start()].strip()
                a_text = body[ans_m.start():].strip()
                # Trim if next Question or PART leaked into a_text
                next_part = re.search(r"\n\s*(?:PART\s*[–-]\s*[IVX]+|Question\s+\d+)\b", a_text)
                if next_part:
                    a_text = a_text[:next_part.start()].strip()
            else:
                q_text = body[:3000].strip()
                a_text = ""

            if len(q_text) < 25:
                continue

            marks = extract_marks(q_text)
            q_type = classify_question_type(q_text, code)
            topics = match_topics(q_text + "\n" + a_text[:800], code)

            records.append({
                "subject_code": code,
                "subject_short": subj_short,
                "session": session,
                "year": year,
                "exam_month": exam_month,
                "question_num": f"Q{q_num}",
                "part": "",
                "marks": marks,
                "question_type": q_type,
                "topics_json": json.dumps(topics),
                "question_text": q_text,
                "answer_text": a_text,
                "source_file": os.path.basename(pdf_path),
            })

    return records


def parse_standalone_pyq_pdf(pdf_path: str) -> list[dict]:
    """Parse a standalone PYQ PDF (used when Guideline Answer wasn't available for that subject/session)."""
    fname = os.path.basename(pdf_path)
    code = resolve_subject_code(fname)
    if not code or code not in SUBJECTS:
        return []
    session, year, exam_month = parse_session_from_path(pdf_path)
    reader = pypdf.PdfReader(pdf_path)
    full_text = "\n".join(clean_page_text(p.extract_text() or "") for p in reader.pages)

    # Standalone PYQs use "1. ...", "2. ..." at start of line
    splits = re.split(r"(?=\n\s*[1-6]\.\s+[A-Z(])", "\n" + full_text)
    records = []
    for block in splits:
        m = re.match(r"\s*([1-6])\.\s+(.*)", block, re.DOTALL)
        if not m:
            continue
        q_num = m.group(1)
        q_text = m.group(2).strip()
        if len(q_text) < 30:
            continue
        marks = extract_marks(q_text)
        q_type = classify_question_type(q_text, code)
        topics = match_topics(q_text, code)
        records.append({
            "subject_code": code,
            "subject_short": SUBJECTS[code]["short"],
            "session": session,
            "year": year,
            "exam_month": exam_month,
            "question_num": f"Q{q_num}",
            "part": "",
            "marks": marks,
            "question_type": q_type,
            "topics_json": json.dumps(topics),
            "question_text": q_text,
            "answer_text": "",
            "source_file": fname,
        })
    return records


def chunk_pdf_for_knowledge(pdf_path: str, doc_type: str, chunk_size: int = 1400, overlap: int = 200) -> list[dict]:
    """Extract and chunk an ICSI Module or Amendment Supplement PDF for FTS5/RAG."""
    fname = os.path.basename(pdf_path)
    code = resolve_subject_code(fname) or "GEN"
    subj_short = SUBJECTS[code]["short"] if code in SUBJECTS else "GENERAL"
    reader = pypdf.PdfReader(pdf_path)
    chunks = []

    for page_idx, page in enumerate(reader.pages):
        raw = (page.extract_text() or "").strip()
        if len(raw) < 80:
            continue
        # Infer heading from first non-empty line
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
        title = lines[0][:120] if lines else fname

        start = 0
        c_idx = 0
        while start < len(raw):
            end = start + chunk_size
            segment = raw[start:end].strip()
            if len(segment) >= 80:
                chunks.append({
                    "doc_type": doc_type,
                    "subject_code": code,
                    "subject_short": subj_short,
                    "title": title,
                    "page_num": page_idx + 1,
                    "chunk_index": c_idx,
                    "content": segment,
                    "source_file": fname,
                })
            if end >= len(raw):
                break
            start = end - overlap
            c_idx += 1

    return chunks
