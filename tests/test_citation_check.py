import pytest
from core.citation_check import extract_citations, verify_citations


# 1. Format normalization & extraction tests (18 cases)
@pytest.mark.parametrize(
    "text, expected_canon",
    [
        ("Under Section 173 of the Companies Act, 2013", "SEC:173"),
        ("As per Sec. 173, board meeting notice", "SEC:173"),
        ("Read with S.173 of the Act", "SEC:173"),
        ("Under section 173(1)(a) notice is required", "SEC:173(1)(A)"),
        ("Section 134(3)(c) Director Responsibility Statement", "SEC:134(3)(C)"),
        ("Sec 230A special provision", "SEC:230A"),
        ("Pursuant to Rule 11 of Companies Rules", "RULE:11"),
        ("Under Rule 3(1) of CSR Rules", "RULE:3(1)"),
        ("Regulation 17(1) of SEBI (LODR) Regulations, 2015", "REG:17(1)"),
        ("Reg. 23 deals with Related Party Transactions", "REG:23"),
        ("Para 1.3.7 of SS-1 applies to short notice", "SS-1:PARA:1.3.7"),
        ("SS-1, Para 1.3 requires agenda notes", "SS-1:PARA:1.3"),
        ("Secretarial Standard-2 governs general meetings", "SS-2"),
        ("File Form MR-3 for Secretarial Audit", "FORM:MR-3"),
        ("Annual Return in MGT-7 and AOC-4", "FORM:MGT-7"),
        ("Appoint director via DIR-12", "FORM:DIR-12"),
        ("Code of Conduct in Schedule IV", "SCHED:IV"),
        ("Schedule 5 managerial remuneration", "SCHED:V"),
    ],
)
def test_extract_citations_formats(text, expected_canon):
    cits = extract_citations(text)
    canons = [c["canonical"] for c in cits]
    assert expected_canon in canons


# 2. False-positive trap tests (10 cases)
@pytest.mark.parametrize(
    "trap_text",
    [
        "In this section of the report, we discuss governance.",
        "A cross-section of stakeholders attended the meeting.",
        "The financial section shows strong growth.",
        "Refer to page 173 of the module.",
        "See p. 12 and pp. 14-18 for details.",
        "Penalty of Rs. 173 or ₹ 500 per day.",
        "Applicable for December 2026 and June 2025.",
        "Companies Act, 2013 and SEBI Regulations, 2015.",
        "Section 2013 is a year trap, not a section.",
        "Rule 999 and Regulation 999 are out of statutory bounds.",
    ],
)
def test_false_positive_traps(trap_text):
    cits = extract_citations(trap_text)
    assert cits == []


# 3. Verification status classification tests (6 cases)
def test_verify_status_verified_in_context():
    ctx = "As per Section 173 of the Companies Act, 2013 read with Para 1.3 of SS-1."
    out = "Notice is governed by Sec. 173 and SS-1 Para 1.3."
    res = verify_citations(out, ctx, corpus_whitelist=frozenset())
    statuses = {c["canonical"]: c["status"] for c in res["citations"]}
    assert statuses["SEC:173"] == "VERIFIED"
    assert statuses["SS-1:PARA:1.3"] == "VERIFIED"
    assert res["summary"]["unverified"] == 0


def test_verify_status_in_corpus():
    ctx = "Board meeting provisions."
    whitelist = frozenset({"SEC:204", "FORM:MR-3"})
    out = "Secretarial Audit under Section 204 requires Form MR-3."
    res = verify_citations(out, ctx, corpus_whitelist=whitelist)
    statuses = {c["canonical"]: c["status"] for c in res["citations"]}
    assert statuses["SEC:204"] == "IN_CORPUS"
    assert statuses["FORM:MR-3"] == "IN_CORPUS"
    assert res["summary"]["in_corpus"] == 2


def test_verify_status_unverified():
    ctx = "Section 149 deals with independent directors."
    whitelist = frozenset({"SEC:149"})
    out = "Under Section 149 and Section 599(9) and Form MR-99, file report."
    res = verify_citations(out, ctx, corpus_whitelist=whitelist)
    statuses = {c["canonical"]: c["status"] for c in res["citations"]}
    assert statuses["SEC:149"] == "VERIFIED"
    assert statuses["SEC:599(9)"] == "UNVERIFIED"
    assert statuses["FORM:MR-99"] == "UNVERIFIED"
    assert res["summary"]["verified"] == 1
    assert res["summary"]["unverified"] == 2


def test_verify_base_section_matches_subclause():
    ctx = "Section 173 of the Companies Act, 2013."
    out = "Under S.173(3), seven days notice is required."
    res = verify_citations(out, ctx, corpus_whitelist=frozenset())
    assert res["citations"][0]["status"] == "VERIFIED"


def test_verify_empty_output():
    res = verify_citations("", "Section 173", corpus_whitelist=frozenset())
    assert res["citations"] == []
    assert res["summary"]["total"] == 0


def test_verify_deduplicates_canonical():
    out = "Section 173 and Sec. 173 and S.173 all refer to the same section."
    res = verify_citations(out, "Section 173", corpus_whitelist=frozenset())
    assert len(res["citations"]) == 1
    assert res["citations"][0]["canonical"] == "SEC:173"
