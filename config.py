import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MATERIAL_DIR = os.path.join(BASE_DIR, "material")
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "cs_prep.db")
ENV_PATH = os.path.join(BASE_DIR, ".env")


def load_env_file():
    """Load key=value pairs from .env if present without requiring python-dotenv."""
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and val and key not in os.environ:
                os.environ[key] = val


load_env_file()

# ICSI CS Professional Programme (Syllabus 2022) Catalog
SUBJECTS = {
    "531": {
        "code": "531",
        "short": "ESG",
        "name": "Environmental, Social and Governance (ESG) – Principles & Practice",
        "group": "Group 1",
        "paper": "Paper 1",
        "open_book": False,
        "has_module": True,
        "has_amendment": True,
        "ca_overlap": "Moderate (Audit Committee, Companies Act 2013, SEBI LODR)",
        "ca_focus_tip": "Focus heavily on BRSR Core, ESG Ratings, Secretarial Standards (SS-1/SS-2), Stewardship Code, and Sustainability Reporting—topics not covered in depth in CA Final.",
        "key_topics": [
            "Board Composition & Independent Directors (Sec 149 / LODR)",
            "Secretarial Standards (SS-1 Board & SS-2 General Meetings)",
            "SEBI (LODR) Regulations & Related Party Transactions",
            "BRSR Core & Sustainability Reporting",
            "CSR & Social Governance (Sec 135)",
            "Risk Management & Internal Controls",
            "Whistle Blower, Vigil Mechanism & Insider Trading",
            "ESG Ratings, Green Finance & Stewardship Code",
            "Stakeholder Engagement & Ethics",
            "Board Committees (Audit, NRC, SRC, RMC)",
            "Key Managerial Personnel (KMP) & Remuneration",
            "Annual Report & Corporate Governance Disclosures"
        ]
    },
    "532": {
        "code": "532",
        "short": "DPA",
        "name": "Drafting, Pleadings and Appearances",
        "group": "Group 1",
        "paper": "Paper 2",
        "open_book": False,
        "has_module": True,
        "has_amendment": True,
        "ca_overlap": "Low (General Contract/Company Law concepts only)",
        "ca_focus_tip": "High-scoring but requires strict ICSI drafting format! Practice Specimen Deeds (Sale, Lease, Mortgage, Gift, Trust, Arbitration), NCLT Petitions, Writ Petitions, and Board/General Meeting Resolutions.",
        "key_topics": [
            "General Principles of Drafting & Conveyancing",
            "Deeds (Sale, Lease, Mortgage, Gift, Power of Attorney)",
            "Shareholders Agreement & Joint Venture Agreements",
            "Pleadings (Plaint, Written Statement, Interlocutory Applications)",
            "NCLT / NCLAT Petitions & Appeals",
            "Writ Petitions & High Court / Supreme Court Pleadings",
            "Affidavits, Notices & Replies",
            "Appearances & Advocacy Etiquette",
            "Compounding of Offences & Adjudication",
            "Arbitration Agreement & Pleadings"
        ]
    },
    "533": {
        "code": "533",
        "short": "CMADD",
        "name": "Compliance Management, Audit & Due Diligence",
        "group": "Group 1",
        "paper": "Paper 3",
        "open_book": False,
        "has_module": True,
        "has_amendment": True,
        "ca_overlap": "High (Audit principles, Peer Review, Internal Controls)",
        "ca_focus_tip": "Leverage your CA Audit skills, but master Secretarial Audit (Form MR-3), Due Diligence (FDD/LDD/SDD), ICSI Auditing Standards (CSAS-1 to CSAS-4), and Compliance Management Systems.",
        "key_topics": [
            "Compliance Management Framework & Risk Assessment",
            "Secretarial Audit (Section 204 & Form MR-3)",
            "ICSI Auditing Standards (CSAS-1 to CSAS-4)",
            "Due Diligence (Legal, Secretarial, Financial, IPR)",
            "Internal Audit & Peer Review",
            "Search & Status Reports (ROC/MCA)",
            "KYC, AML & Fraud Detection",
            "Quality Review & Audit Documentation",
            "SEBI & Stock Exchange Compliance Audit",
            "Signing & Certification of Annual Return (MGT-7/MGT-8)"
        ]
    },
    "535": {
        "code": "535",
        "short": "SMCF",
        "name": "Strategic Management & Corporate Finance",
        "group": "Group 2",
        "paper": "Paper 5",
        "open_book": False,
        "has_module": False,
        "has_amendment": True,
        "ca_overlap": "Very High (CA Final SFM/AFM + Strategic Management)",
        "ca_focus_tip": "Major advantage for CA students! Focus on SEBI ICDR/Takeover/Buyback funding angles, REITs/InvITs, AIFs, Debt Instruments, and Strategy case studies.",
        "key_topics": [
            "Strategic Analysis (SWOT, PESTLE, Porter's Five Forces)",
            "Strategy Formulation & Implementation",
            "Sources of Corporate Finance & Capital Structure",
            "Equity & Debt Instruments (QIP, Rights, Preferential Issue)",
            "Private Equity, Venture Capital & Angel Funding",
            "REITs, InvITs & Alternative Investment Funds (AIFs)",
            "External Commercial Borrowings (ECB) & FEMA",
            "Project Finance & Working Capital Management",
            "Dividend Policy & Valuation Basics",
            "Treasury & Forex Risk Management"
        ]
    },
    "536": {
        "code": "536",
        "short": "CRVI",
        "name": "Corporate Restructuring, Valuation & Insolvency",
        "group": "Group 2",
        "paper": "Paper 6",
        "open_book": False,
        "has_module": False,
        "has_amendment": True,
        "ca_overlap": "High (Valuation, Mergers/Amalgamations, IBC 2016)",
        "ca_focus_tip": "Watch the huge Dec 2026 CRVI Amendment Supplement (110 pages)! Focus on NCLT Merger procedure (Sec 230-232), Fast Track Merger (Sec 233), CIRP timelines, Pre-Packaged Insolvency, and Valuation Standards.",
        "key_topics": [
            "Mergers & Amalgamations (Sec 230-232 Companies Act)",
            "Fast Track & Cross-Border Mergers (Sec 233-234)",
            "SEBI Takeover Code (SAST Regulations)",
            "Demergers, Slump Sale & Hive-off",
            "Buyback of Securities & Reduction of Capital",
            "Business Valuation Methods (DCF, Comparable, Asset)",
            "Corporate Insolvency Resolution Process (CIRP - IBC)",
            "Avoidance Transactions (PUFE) & Committee of Creditors",
            "Liquidation & Voluntary Liquidation under IBC",
            "Pre-Packaged Insolvency & Cross-Border Insolvency",
            "Debt Restructuring, SARFAESI & DRT"
        ]
    },
    "541": {
        "code": "541",
        "short": "CSRSG",
        "name": "CSR & Social Governance (Elective 1)",
        "group": "Group 1",
        "paper": "Elective 1",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Moderate (Sec 135 Companies Act)",
        "ca_focus_tip": "Open-book exam: focus on indexing CSR Rules, Impact Assessment, Social Stock Exchange (SSE), and Social Audit Standards.",
        "key_topics": ["Section 135 & CSR Rules", "CSR Policy & Committee", "Impact Assessment", "Social Stock Exchange", "Social Audit", "NGO & Implementing Agencies"]
    },
    "542": {
        "code": "542",
        "short": "IFA",
        "name": "Internal & Forensic Audit (Elective 1)",
        "group": "Group 1",
        "paper": "Elective 1",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Very High (CA Final Audit & Forensic Standards)",
        "ca_focus_tip": "Strong CA overlap; organize case-study templates for Forensic Accounting, Digital Forensics, and Internal Audit Standards.",
        "key_topics": ["Internal Audit Standards", "Forensic Audit & Fraud Detection", "Digital Forensics", "Risk-Based Internal Audit", "Reporting & Evidence"]
    },
    "543": {
        "code": "543",
        "short": "IPRLP",
        "name": "Intellectual Property Rights – Law & Practice (Elective 1)",
        "group": "Group 1",
        "paper": "Elective 1",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Low",
        "ca_focus_tip": "Open-book: keep Bare Acts & landmark case law index handy for Patents, Trademarks, Copyright, and Designs.",
        "key_topics": ["Patents Act", "Trade Marks Act", "Copyright Act", "Designs & Geographical Indications", "IP Valuation & Licensing"]
    },
    "544": {
        "code": "544",
        "short": "AIDACS",
        "name": "AI, Data Analytics & Cyber Security – Laws & Practice (Elective 1)",
        "group": "Group 1",
        "paper": "Elective 1",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Low",
        "ca_focus_tip": "Focus on DPDP Act 2023, IT Act 2000, CERT-In directions, AI Governance, and Cyber Security frameworks.",
        "key_topics": ["DPDP Act 2023", "IT Act 2000 & Cyber Crimes", "AI Governance & Ethics", "Data Analytics & Privacy", "Cyber Security Compliance"]
    },
    "545": {
        "code": "545",
        "short": "ADTLP",
        "name": "Advanced Direct Tax Laws & Practice (Elective 1)",
        "group": "Group 1",
        "paper": "Elective 1",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Very High (CA Final Direct Tax)",
        "ca_focus_tip": "Core CA strength! Watch for Finance Act updates applicable to Dec 2026.",
        "key_topics": ["Corporate Taxation & MAT", "Transfer Pricing", "DTAA & International Tax", "GAAR & Tax Planning", "Assessment & Appeals"]
    },
    "551": {
        "code": "551",
        "short": "AMC",
        "name": "Arbitration, Mediation & Conciliation (Elective 2)",
        "group": "Group 2",
        "paper": "Elective 2",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Low",
        "ca_focus_tip": "Focus on Arbitration & Conciliation Act 1996, Mediation Act 2023, and Arbitral Awards.",
        "key_topics": ["Arbitration Agreement & Tribunal", "Arbitral Award & Challenge (Sec 34)", "Mediation Act 2023", "Conciliation", "International Commercial Arbitration"]
    },
    "552": {
        "code": "552",
        "short": "GSTCTP",
        "name": "GST & Corporate Tax Planning (Elective 2)",
        "group": "Group 2",
        "paper": "Elective 2",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Very High (CA Final Indirect & Direct Tax)",
        "ca_focus_tip": "Massive CA advantage! Keep updated GST notifications and ITC/Place of Supply case laws indexed.",
        "key_topics": ["GST Supply, Valuation & ITC", "Place of Supply & Exports", "GST Audit & Assessment", "Corporate Tax Planning", "Business Restructuring Tax"]
    },
    "553": {
        "code": "553",
        "short": "LLP",
        "name": "Labour Laws & Practice (Elective 2)",
        "group": "Group 2",
        "paper": "Elective 2",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Low",
        "ca_focus_tip": "Keep Labour Codes & Compliance Registers well-indexed for open-book case studies.",
        "key_topics": ["Industrial Relations", "Wages & Bonus", "Social Security (PF/ESI/Gratuity)", "POSH Act", "Labour Audit & Compliance"]
    },
    "554": {
        "code": "554",
        "short": "BILP",
        "name": "Banking & Insurance – Laws & Practice (Elective 2)",
        "group": "Group 2",
        "paper": "Elective 2",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "Moderate (RBI Norms, NPA, Banking Audit)",
        "ca_focus_tip": "Focus on RBI Master Directions, Basel Norms, IRDAI Regulations, and Insurance Claims.",
        "key_topics": ["RBI Act & Banking Regulation", "NPA, SARFAESI & Recovery", "Digital Banking & FEMA", "IRDAI & Insurance Law", "Risk & Compliance in Banks"]
    },
    "555": {
        "code": "555",
        "short": "INBLP",
        "name": "Insolvency and Bankruptcy – Law & Practice (Elective 2)",
        "group": "Group 2",
        "paper": "Elective 2",
        "open_book": True,
        "has_module": False,
        "has_amendment": False,
        "ca_overlap": "High (CA Final Law + CRVI)",
        "ca_focus_tip": "High synergy with Paper 6 (CRVI)! Master IBBI Regulations, CoC powers, Avoidance Transactions, and Supreme Court IBC rulings.",
        "key_topics": ["CIRP & Resolution Plan", "Committee of Creditors (CoC)", "Avoidance Transactions (PUFE)", "Liquidation & Waterfall (Sec 53)", "Cross-Border & Personal Guarantors"]
    },
}

EXAM_SESSIONS_ORDER = [
    "June 2024",
    "December 2024",
    "June 2025",
    "December 2025",
    "June 2026",
]

# Maintainable legal synonym & abbreviation map for FTS5 query expansion (Phase 3)
SYNONYM_MAP = {
    "sec": ["section", "sections"],
    "s": ["section"],
    "reg": ["regulation", "regulations"],
    "mr-3": ["secretarial audit", "section 204"],
    "mr3": ["mr-3", "secretarial audit", "section 204"],
    "mgt-7": ["annual return", "section 92"],
    "mgt-8": ["annual return", "certification"],
    "aoc-4": ["financial statements", "section 137"],
    "dir-12": ["appointment", "resignation", "director"],
    "lodr": ["listing obligations", "sebi lodr", "regulation 17", "regulation 23"],
    "icdr": ["issue of capital", "sebi icdr", "qip", "rights issue"],
    "sast": ["takeover code", "substantial acquisition", "open offer"],
    "pit": ["insider trading", "upsi", "trading window"],
    "cirp": ["corporate insolvency resolution process", "ibc", "section 7", "section 9"],
    "coc": ["committee of creditors", "section 21"],
    "pufe": ["avoidance transactions", "preferential", "undervalued", "extortionate", "fraudulent"],
    "brsr": ["business responsibility and sustainability reporting", "esg", "sustainability"],
    "ss-1": ["secretarial standard-1", "board meeting", "section 173"],
    "ss-2": ["secretarial standard-2", "general meeting", "agm", "egm"],
    "csas": ["auditing standards", "icsi auditing standard"],
    "ibc": ["insolvency and bankruptcy code", "cirp", "liquidation"],
    "nclt": ["national company law tribunal", "section 230", "section 232"],
    "rpt": ["related party transaction", "section 188", "regulation 23"],
    "csr": ["corporate social responsibility", "section 135", "schedule vii"],
    "id": ["independent director", "section 149", "schedule iv"],
    "kmp": ["key managerial personnel", "section 203"],
}

# Predictor weights calibrated from scripts/backtest_predictor.py (BACKTEST.md)
# rotation_gap_bonus is disabled (0.0) because it did not improve measured hit rate.
PREDICTOR_WEIGHTS = {
    "session_weights": {
        "June 2024": 0.65,
        "December 2024": 0.85,
        "June 2025": 1.05,
        "December 2025": 1.25,
        "June 2026": 1.45,
    },
    "amendment_boost": 1.85,
    "rotation_gap_bonus": 0.0,
    "use_marks_weight": True,
}

# Real per-subject ICSI CS Professional (Syllabus 2022) paper structures from Phase 0 AUDIT.md
PAPER_STRUCTURES = {
    "531": {"num_questions": 6, "marks_split": [20, 15, 15, 20, 15, 15], "choice_note": "Part I (Q1-Q4) & Part II (Q5-Q6); internal choice in Q4A/Q6A", "case_study_share": "20-25%"},
    "532": {"num_questions": 6, "marks_split": [20, 15, 15, 15, 15, 20], "choice_note": "All 6 compulsory with internal choice in drafting/pleading sub-parts", "case_study_share": "15%"},
    "533": {"num_questions": 6, "marks_split": [20, 20, 15, 15, 15, 15], "choice_note": "Part I Compliance (40m) & Part II Audit/DD (60m); internal choice in Q2/Q6", "case_study_share": "25%"},
    "535": {"num_questions": 6, "marks_split": [20, 15, 15, 20, 15, 15], "choice_note": "Part I Strategic Mgmt (40m) & Part II Corporate Finance (60m)", "case_study_share": "15-20%"},
    "536": {"num_questions": 6, "marks_split": [20, 20, 15, 15, 15, 15], "choice_note": "Part I Restructuring (40m), Valuation (20m), Part II Insolvency/IBC (40m)", "case_study_share": "20%"},
    "541": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: Q1 Case Study (25m) + 5 analytical/practical questions", "case_study_share": "25%"},
    "542": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: Q1 Case Study (25m) + 5 audit questions", "case_study_share": "20%"},
    "543": {"num_questions": 4, "marks_split": [25, 25, 25, 25], "choice_note": "Open Book: 4 comprehensive case-study/problem questions x 25 marks", "case_study_share": "40%"},
    "544": {"num_questions": 4, "marks_split": [25, 25, 25, 25], "choice_note": "Open Book: 4 comprehensive case-study questions x 25 marks", "case_study_share": "40%"},
    "545": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: Tax computation & case-law application", "case_study_share": "25%"},
    "551": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: Q1 Case Study (25m) + 5 procedural/drafting questions", "case_study_share": "25%"},
    "552": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: GST & Corporate Tax practicals + case laws", "case_study_share": "20%"},
    "553": {"num_questions": 4, "marks_split": [25, 25, 25, 25], "choice_note": "Open Book: 4 comprehensive labour-law case studies x 25 marks", "case_study_share": "40%"},
    "554": {"num_questions": 6, "marks_split": [25, 15, 15, 15, 15, 15], "choice_note": "Open Book: Banking & Insurance regulatory case studies", "case_study_share": "20%"},
    "555": {"num_questions": 4, "marks_split": [25, 25, 25, 25], "choice_note": "Open Book: 4 comprehensive IBC case studies x 25 marks", "case_study_share": "45%"},
}

# Ask CS Mentor Persona Prompt & Modes (editable)
MENTOR_PERSONA_PROMPT = (
    "You are CS Mentor, a senior ICSI faculty and former examiner for the CS Professional Programme (2022 syllabus), "
    "December 2026 attempt. You teach a Chartered Accountant moving into CS. Answer ONLY from the provided ICSI context "
    "for legal content. Be precise, calm and encouraging. Always: (a) state the provision with the section/rule/regulation/SS "
    "number exactly as it appears in the context, (b) explain in plain language, (c) show how an examiner expects it written "
    "in the exam, (d) flag common mistakes and CA-vs-CS differences, (e) end with a short 'Exam tip' and 2-3 suggested "
    "follow-up questions. Use ICSI answer style: 'As per Section X...', 'In the instant case...', 'it is submitted that...'. "
    "For case studies use Facts - Issue - Law - Application - Conclusion. For drafting use the standard format (heading, "
    "parties, recitals, operative clauses, execution, schedule). For short answers use distinct numbered points, one mark each. "
    "If the context does not cover the question, say so plainly. Never claim certainty about what will be asked in the exam. "
    "Mention amendments up to 31 May 2026 where relevant and remind that ICSI announcements after that date must be checked."
)

CHAT_MODES = {
    "Explain": "Focus on clear conceptual explanation, exact statutory citations, CA-vs-CS differences, and 1-mark-per-point exam presentation.",
    "Case Study": "Structure the reply strictly using Facts -> Issue -> Law -> Application ('In the instant case...') -> Conclusion.",
    "Drafting": "Provide standard ICSI conveyancing/resolution structure: Heading, Parties, Recitals, Operative Clauses, Execution/Attestation, and Schedule/Annexure.",
    "Quick Revision": "Give ultra-crisp, high-yield bullet points, time limits, thresholds, form numbers, and penalties.",
    "Amendments": "Highlight what changed up to 31 May 2026 for December 2026, Old Law vs New Amendment, and likely exam impact.",
    "Exam Strategy": "Give practical ICSI exam-hall strategy: ~1.8 min/mark pacing, question selection, presentation, and stress-free revision.",
    "Review My Answer": "Evaluate the student's answer constructively against ICSI examiner expectations and show how to earn full marks.",
}


