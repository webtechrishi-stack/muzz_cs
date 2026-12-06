"""Walk-forward backtest of the CS Professional topic predictor across Dec 2025 & Jun 2026."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import SUBJECTS, EXAM_SESSIONS_ORDER
from core.db import db_session
from core.rag import search_knowledge

SESSION_INDEX = {s: i for i, s in enumerate(EXAM_SESSIONS_ORDER)}


def score_topics_variant(subject_code: str, train_questions: list[dict], latest_train_session: str, variant: str, amend_topics: set[str]) -> list[str]:
    subj = SUBJECTS[subject_code]
    scores = {t: 0.0 for t in subj["key_topics"]}
    appearances = {t: 0 for t in subj["key_topics"]}
    in_latest = {t: False for t in subj["key_topics"]}

    for q in train_questions:
        try:
            q_topics = json.loads(q.get("topics_json") or "[]")
        except Exception:
            q_topics = []
        sess = q.get("session") or ""
        s_idx = SESSION_INDEX.get(sess, 0)
        recency_w = 0.65 + 0.20 * s_idx if variant != "frequency_only" else 1.0
        marks_w = min(2.0, max(0.8, (q.get("marks") or 5) / 10.0)) if variant in ("+marks_weight", "+amendment_boost", "+rotation_gap") else 1.0

        for t in q_topics:
            if t in scores:
                appearances[t] += 1
                scores[t] += recency_w * marks_w
                if sess == latest_train_session:
                    in_latest[t] = True

    if variant in ("+amendment_boost", "+rotation_gap"):
        for t in amend_topics:
            if t in scores:
                scores[t] += 1.85

    if variant == "+rotation_gap":
        for t in scores:
            if appearances[t] >= 1 and not in_latest[t]:
                scores[t] += 0.90

    ranked = sorted(scores.items(), key=lambda x: (x[1], appearances[x[0]]), reverse=True)
    return [t for t, _ in ranked]


def run_backtest():
    with db_session() as conn:
        all_q = [dict(r) for r in conn.execute("SELECT * FROM questions").fetchall()]

    # Precompute amendment-linked topics per subject
    amend_map = {}
    for code, subj in SUBJECTS.items():
        amend_set = set()
        for t in subj["key_topics"]:
            if search_knowledge(t, subject_code=code, doc_type="amendment", limit=2):
                amend_set.add(t)
        amend_map[code] = amend_set

    target_cycles = ["December 2025", "June 2026"]
    variants = ["frequency_only", "recency_weighted", "+marks_weight", "+amendment_boost", "+rotation_gap"]
    ks = [5, 10, 15]

    results = []
    for target in target_cycles:
        t_idx = SESSION_INDEX[target]
        prior_sessions = set(EXAM_SESSIONS_ORDER[:t_idx])
        latest_prior = EXAM_SESSIONS_ORDER[t_idx - 1]

        for variant in variants:
            for k in ks:
                hit_rates = []
                marks_covs = []
                for code in SUBJECTS:
                    train_qs = [q for q in all_q if q["subject_code"] == code and q["session"] in prior_sessions]
                    test_qs = [q for q in all_q if q["subject_code"] == code and q["session"] == target]
                    if not train_qs or not test_qs:
                        continue

                    actual_topics = set()
                    actual_marks_by_topic = {}
                    total_test_marks = 0.0
                    for q in test_qs:
                        m = float(q.get("marks") or 5.0)
                        total_test_marks += m
                        try:
                            q_topics = json.loads(q.get("topics_json") or "[]")
                        except Exception:
                            q_topics = []
                        for t in q_topics:
                            actual_topics.add(t)
                            actual_marks_by_topic[t] = actual_marks_by_topic.get(t, 0.0) + m

                    if not actual_topics:
                        continue

                    ranked = score_topics_variant(code, train_qs, latest_prior, variant, amend_map[code])
                    top_k = ranked[:k]
                    hits = [t for t in top_k if t in actual_topics]
                    hit_rate = len(hits) / min(k, len(ranked))
                    covered_marks = sum(actual_marks_by_topic.get(t, 0.0) for t in hits)
                    # Cap coverage at 100% since a question can match multiple topics
                    marks_cov = min(1.0, covered_marks / max(total_test_marks, 1.0))

                    hit_rates.append(hit_rate)
                    marks_covs.append(marks_cov)

                avg_hr = round(100 * sum(hit_rates) / max(len(hit_rates), 1), 1)
                avg_mc = round(100 * sum(marks_covs) / max(len(marks_covs), 1), 1)
                results.append({
                    "target": target,
                    "variant": variant,
                    "k": k,
                    "subjects_eval": len(hit_rates),
                    "hit_rate_pct": avg_hr,
                    "marks_cov_pct": avg_mc,
                })

    lines = [
        "# Predictor Walk-Forward Backtest (`BACKTEST.md`)\n",
        "Evaluated strictly out-of-sample: for each target cycle (`December 2025`, `June 2026`), the predictor only sees prior cycles.\n",
        "| Target Cycle | Variant | Top-K | Subjects Evaluated | Hit Rate (%) | Marks-Weighted Coverage (%) |",
        "| :--- | :--- | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| {r['target']} | `{r['variant']}` | {r['k']} | {r['subjects_eval']} | {r['hit_rate_pct']}% | {r['marks_cov_pct']}% |"
        )

    # Summarize Top-5 averages across both target cycles
    lines.append("\n## Top-5 Average Across Both Target Cycles\n")
    lines.append("| Variant | Avg Top-5 Hit Rate (%) | Avg Top-5 Marks Coverage (%) |")
    lines.append("| :--- | ---: | ---: |")
    for v in variants:
        sub = [r for r in results if r["variant"] == v and r["k"] == 5]
        ah = round(sum(x["hit_rate_pct"] for x in sub) / max(len(sub), 1), 1)
        am = round(sum(x["marks_cov_pct"] for x in sub) / max(len(sub), 1), 1)
        lines.append(f"| `{v}` | {ah}% | {am}% |")

    with open("BACKTEST.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    run_backtest()
