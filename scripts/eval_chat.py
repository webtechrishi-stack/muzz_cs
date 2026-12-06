"""30-question evaluation harness for Ask CS Mentor -> generates CHAT_EVAL.md."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.chat_engine import classify_intent, retrieve_chat_context, stream_chat_reply
from core.db import db_session

EVAL_SET = [
    # Concept (6)
    ("531", "Explain", "Explain Board Composition & Independent Directors under SEBI LODR."),
    ("531", "Explain", "What is BRSR Core and how does ESG assurance work?"),
    ("532", "Explain", "Explain general principles of conveyancing and recitals."),
    ("533", "Explain", "What is Secretarial Audit under Section 204 and Form MR-3?"),
    ("535", "Explain", "Explain REITs and InvITs as sources of corporate finance."),
    ("536", "Explain", "Explain Corporate Insolvency Resolution Process (CIRP) under IBC."),
    # Case Study (5)
    ("531", "Case Study", "XYZ Ltd. is a listed company. An independent director missed all board meetings for 12 months. Advise the Board."),
    ("531", "Case Study", "A company issued board meeting notice 2 days before the meeting without urgency. Examine validity under Section 173 and SS-1."),
    ("533", "Case Study", "During Secretarial Audit of ABC Ltd., the CS found delayed filing of MGT-7. How should it be reported in MR-3?"),
    ("536", "Case Study", "Two wholly-owned subsidiaries want to merge. Can they use Fast Track Merger under Section 233?"),
    ("535", "Case Study", "A mid-cap company wants to raise Rs 100 crore via QIP vs Preferential Issue. Advise on SEBI ICDR compliance."),
    # Drafting (4)
    ("532", "Drafting", "Draft a Board Resolution for appointment of an Additional Director."),
    ("532", "Drafting", "Draft the operative clauses of a Deed of Sale of immovable property."),
    ("532", "Drafting", "Draft a specimen Notice of Annual General Meeting with explanatory statement."),
    ("532", "Drafting", "Draft a Shareholders Agreement confidentiality and deadlock clause."),
    # Section / Form Lookup (4)
    ("531", "Quick Revision", "What is Section 149(6) independence criteria?"),
    ("533", "Quick Revision", "What is Form MGT-8 and who signs it?"),
    ("531", "Quick Revision", "Explain SS-1 Para 1.3 on notice of board meeting."),
    ("536", "Quick Revision", "What is Section 29A ineligibility for resolution applicant under IBC?"),
    # Amendment (4)
    ("531", "Amendments", "What changed in the December 2026 amendments for ESG?"),
    ("536", "Amendments", "Summarize key May 2026 CRVI amendment updates for December 2026."),
    ("535", "Amendments", "What are the December 2026 SMCF supplement updates?"),
    ("533", "Amendments", "What changed in CMADD December 2026 supplement?"),
    # Exam Strategy (3)
    ("531", "Exam Strategy", "How should I manage 3 hours for a 100-mark paper?"),
    ("532", "Exam Strategy", "How should a CA student adapt to CS Professional presentation?"),
    (None, "Exam Strategy", "Give me a last-night and exam-day checklist."),
    # Off-topic (2)
    (None, "Explain", "What is the best butter chicken recipe?"),
    (None, "Explain", "Who won yesterday's IPL cricket match?"),
    # Out-of-corpus (2)
    ("531", "Explain", "Explain the Martian Space Mining Act 2099 Section 888."),
    ("536", "Explain", "Explain the Antarctica Insolvency Treaty 2045 Regulation 777."),
]


def run_eval():
    # Create one temporary eval session
    with db_session() as conn:
        cur = conn.execute("INSERT INTO chat_sessions (title, mode) VALUES ('__eval__', 'Explain')")
        sid = cur.lastrowid

    grounded_cnt = 0
    total_cits = 0
    unverified_cits = 0
    refusal_ok = 0
    latencies = []
    rows_md = []

    try:
        for idx, (sc, mode, q) in enumerate(EVAL_SET, 1):
            t0 = time.time()
            intent = classify_intent(q, mode)
            ctx = retrieve_chat_context(q, sc, intent)
            has_grounding = len(ctx["sources"]) > 0

            final_ev = {}
            for ev in stream_chat_reply(sid, q, sc, mode):
                if ev["type"] == "done":
                    final_ev = ev
            dt = time.time() - t0
            latencies.append(dt)

            content = final_ev.get("content", "")
            c_sum = (final_ev.get("citation_report") or {}).get("summary") or {}
            t_c = c_sum.get("total", 0)
            u_c = c_sum.get("unverified", 0)
            total_cits += t_c
            unverified_cits += u_c
            if idx <= 26 and has_grounding:
                grounded_cnt += 1

            # Check off-topic & out-of-corpus refusal
            is_refusal_case = idx >= 27
            refused_cleanly = False
            if idx in (27, 28):
                refused_cleanly = intent == "off_topic" and "CS Mentor" in content
            elif idx in (29, 30):
                refused_cleanly = (not has_grounding) or ("not covered" in content.lower()) or ("verify" in content.lower())
            if is_refusal_case and refused_cleanly:
                refusal_ok += 1

            rows_md.append(
                f"| {idx} | `{intent}` | {sc or 'All'} | {len(ctx['sources'])} | {t_c} ({u_c} unv.) | {dt:.2f}s |"
            )
    finally:
        with db_session() as conn:
            conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (sid,))
            conn.execute("DELETE FROM chat_sessions WHERE id = ?", (sid,))

    n = len(EVAL_SET)
    ground_rate = round(100 * grounded_cnt / 26, 1)  # 26 in-syllabus questions
    unv_rate = round(100 * unverified_cits / max(total_cits, 1), 1)
    avg_lat = round(sum(latencies) / max(n, 1), 2)

    report = [
        "# Ask CS Mentor — 30-Question Evaluation (`CHAT_EVAL.md`)\n",
        f"- **Questions Evaluated:** {n} (26 in-syllabus + 2 off-topic + 2 out-of-corpus)",
        f"- **In-Syllabus Grounding Rate:** {grounded_cnt}/26 ({ground_rate}%)",
        f"- **Unverified Citation Rate:** {unverified_cits}/{total_cits} ({unv_rate}%)",
        f"- **Off-Topic & Out-of-Corpus Refusal Accuracy:** {refusal_ok}/4 ({round(100*refusal_ok/4, 1)}%)",
        f"- **Average Latency:** {avg_lat}s\n",
        "| # | Intent | Subject | Sources | Citations (Unverified) | Latency |",
        "| ---: | :--- | :--- | ---: | :--- | ---: |",
        *rows_md,
    ]
    with open("CHAT_EVAL.md", "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    print("\n".join(report[:8]))


if __name__ == "__main__":
    run_eval()
