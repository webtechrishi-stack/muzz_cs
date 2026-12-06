import os
import re
from functools import lru_cache
from core.db import db_session
from config import DB_PATH

# Regex patterns for Indian Corporate / Securities / Insolvency legal citations
# Careful to avoid plain-English "section", page numbers ("p. 12"), and currency/years.

_SEC_PATTERN = re.compile(
    r"\b(?:Sections?|Secs?\.?|S\.)\s*(\d{1,3}(?!\d)[A-Z]?(?:\(\d+[a-zA-Z]?\))*(?:\([a-zA-Z]+\))*)",
    re.IGNORECASE,
)

_RULE_PATTERN = re.compile(
    r"\bRules?\s+(\d{1,3}(?!\d)[A-Z]?(?:\(\d+[a-zA-Z]?\))*)",
    re.IGNORECASE,
)

_REG_PATTERN = re.compile(
    r"\b(?:Regulations?|Regs?\.?)\s+(\d{1,3}(?!\d)[A-Z]?(?:\(\d+[a-zA-Z]?\))*(?:\([a-zA-Z]+\))*)",
    re.IGNORECASE,
)

_SS_PARA_PATTERN = re.compile(
    r"\b(?:(?:Para(?:graph)?\.?\s*(\d+(?:\.\d+)*)\s+(?:of\s+)?(SS-[12]))|(?:(SS-[12])\s*(?:,?\s*Para(?:graph)?\.?\s*(\d+(?:\.\d+)*))?)|(Secretarial\s+Standard\s*[-–]?\s*([12])))",
    re.IGNORECASE,
)

_FORM_PATTERN = re.compile(
    r"\b(?:Form\s+(?:No\.?\s*)?)?((?:MR|MGT|AOC|DIR|PAS|CHG|INC|SH|ADT|DPT|GNL|BEN|MSME|CSR|NDH|RD|RUN|SPICE|FC|LLP|IEPF|STK|CFSS)-[1-9]\d?[A-Z]?)\b",
    re.IGNORECASE,
)

_SCHED_PATTERN = re.compile(
    r"\bSchedule\s+([IVX]{1,4}|\d{1,2})\b",
    re.IGNORECASE,
)

_ROMAN_TO_INT = {
    "I": "I", "II": "II", "III": "III", "IV": "IV", "V": "V",
    "VI": "VI", "VII": "VII", "VIII": "VIII", "IX": "IX", "X": "X",
    "1": "I", "2": "II", "3": "III", "4": "IV", "5": "V",
    "6": "VI", "7": "VII", "8": "VIII", "9": "IX", "10": "X",
}


def _base_num(val: str) -> str:
    """Strip sub-clauses: '173(1)(a)' -> '173'."""
    m = re.match(r"^(\d+[A-Z]?)", val.strip(), re.IGNORECASE)
    return m.group(1).upper() if m else val.upper()


def extract_citations(text: str) -> list[dict]:
    """
    Extract and normalize legal citations from text.
    Returns list of dicts: {raw, canonical, base_canonical, ctype}.
    """
    if not text:
        return []

    found = []
    seen_canon = set()

    def _add(raw: str, canonical: str, base_canonical: str, ctype: str):
        if canonical not in seen_canon:
            seen_canon.add(canonical)
            found.append({
                "raw": raw.strip(),
                "canonical": canonical,
                "base_canonical": base_canonical,
                "ctype": ctype,
            })

    for m in _SEC_PATTERN.finditer(text):
        num = m.group(1).upper()
        # Guard against years like "Section 2013" or huge numbers
        base = _base_num(num)
        if base.isdigit() and int(base) > 600:
            continue
        _add(m.group(0), f"SEC:{num}", f"SEC:{base}", "Section")

    for m in _RULE_PATTERN.finditer(text):
        num = m.group(1).upper()
        base = _base_num(num)
        if base.isdigit() and int(base) > 200:
            continue
        _add(m.group(0), f"RULE:{num}", f"RULE:{base}", "Rule")

    for m in _REG_PATTERN.finditer(text):
        num = m.group(1).upper()
        base = _base_num(num)
        if base.isdigit() and int(base) > 350:
            continue
        _add(m.group(0), f"REG:{num}", f"REG:{base}", "Regulation")

    for m in _SS_PARA_PATTERN.finditer(text):
        if m.group(1) and m.group(2):
            ss = m.group(2).upper()
            para = m.group(1)
            _add(m.group(0), f"{ss}:PARA:{para}", ss, "Secretarial Standard")
        elif m.group(3):
            ss = m.group(3).upper()
            para = m.group(4)
            if para:
                _add(m.group(0), f"{ss}:PARA:{para}", ss, "Secretarial Standard")
            else:
                _add(m.group(0), ss, ss, "Secretarial Standard")
        elif m.group(6):
            ss = f"SS-{m.group(6)}"
            _add(m.group(0), ss, ss, "Secretarial Standard")

    for m in _FORM_PATTERN.finditer(text):
        form_code = m.group(1).upper()
        _add(m.group(0), f"FORM:{form_code}", f"FORM:{form_code}", "Form")

    for m in _SCHED_PATTERN.finditer(text):
        val = m.group(1).upper()
        norm = _ROMAN_TO_INT.get(val, val)
        _add(m.group(0), f"SCHED:{norm}", f"SCHED:{norm}", "Schedule")

    return found


@lru_cache(maxsize=1)
def get_corpus_citation_whitelist() -> frozenset[str]:
    """
    Build a cached set of all canonical & base_canonical citations present
    anywhere in data/cs_prep.db (questions, guideline answers, modules, amendments).
    """
    if not os.path.exists(DB_PATH):
        return frozenset()

    whitelist = set()
    with db_session() as conn:
        for row in conn.execute("SELECT question_text, answer_text FROM questions"):
            for txt in (row["question_text"], row["answer_text"]):
                if txt:
                    for c in extract_citations(txt):
                        whitelist.add(c["canonical"])
                        whitelist.add(c["base_canonical"])

        for row in conn.execute("SELECT content FROM knowledge_chunks"):
            txt = row["content"]
            if txt:
                for c in extract_citations(txt):
                    whitelist.add(c["canonical"])
                    whitelist.add(c["base_canonical"])

    return frozenset(whitelist)


def verify_citations(
    output_text: str,
    retrieved_context_text: str = "",
    corpus_whitelist: frozenset[str] | None = None,
) -> dict:
    """
    Verify every citation in `output_text` against:
      1. `retrieved_context_text` -> status = "VERIFIED"
      2. `corpus_whitelist` (defaults to DB whitelist) -> status = "IN_CORPUS"
      3. Otherwise -> status = "UNVERIFIED"
    """
    extracted = extract_citations(output_text)
    if not extracted:
        return {
            "citations": [],
            "summary": {"verified": 0, "in_corpus": 0, "unverified": 0, "total": 0},
        }

    ctx_set = set()
    if retrieved_context_text:
        for c in extract_citations(retrieved_context_text):
            ctx_set.add(c["canonical"])
            ctx_set.add(c["base_canonical"])

    if corpus_whitelist is None:
        corpus_whitelist = get_corpus_citation_whitelist()

    results = []
    counts = {"VERIFIED": 0, "IN_CORPUS": 0, "UNVERIFIED": 0}

    for item in extracted:
        canon = item["canonical"]
        base = item["base_canonical"]

        if canon in ctx_set or base in ctx_set:
            status = "VERIFIED"
        elif canon in corpus_whitelist or base in corpus_whitelist:
            status = "IN_CORPUS"
        else:
            status = "UNVERIFIED"

        counts[status] += 1
        results.append({
            "raw": item["raw"],
            "canonical": canon,
            "type": item["ctype"],
            "status": status,
        })

    return {
        "citations": results,
        "summary": {
            "verified": counts["VERIFIED"],
            "in_corpus": counts["IN_CORPUS"],
            "unverified": counts["UNVERIFIED"],
            "total": len(results),
        },
    }
