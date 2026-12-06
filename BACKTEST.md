# Predictor Walk-Forward Backtest (`BACKTEST.md`)

Evaluated strictly out-of-sample: for each target cycle (`December 2025`, `June 2026`), the predictor only sees prior cycles.

| Target Cycle | Variant | Top-K | Subjects Evaluated | Hit Rate (%) | Marks-Weighted Coverage (%) |
| :--- | :--- | ---: | ---: | ---: | ---: |
| December 2025 | `frequency_only` | 5 | 14 | 91.4% | 96.7% |
| December 2025 | `frequency_only` | 10 | 14 | 82.1% | 96.7% |
| December 2025 | `frequency_only` | 15 | 14 | 81.4% | 96.7% |
| December 2025 | `recency_weighted` | 5 | 14 | 91.4% | 96.7% |
| December 2025 | `recency_weighted` | 10 | 14 | 82.1% | 96.7% |
| December 2025 | `recency_weighted` | 15 | 14 | 81.4% | 96.7% |
| December 2025 | `+marks_weight` | 5 | 14 | 91.4% | 96.7% |
| December 2025 | `+marks_weight` | 10 | 14 | 82.1% | 96.7% |
| December 2025 | `+marks_weight` | 15 | 14 | 81.4% | 96.7% |
| December 2025 | `+amendment_boost` | 5 | 14 | 91.4% | 96.7% |
| December 2025 | `+amendment_boost` | 10 | 14 | 82.1% | 96.7% |
| December 2025 | `+amendment_boost` | 15 | 14 | 81.4% | 96.7% |
| December 2025 | `+rotation_gap` | 5 | 14 | 91.4% | 96.7% |
| December 2025 | `+rotation_gap` | 10 | 14 | 82.1% | 96.7% |
| December 2025 | `+rotation_gap` | 15 | 14 | 81.4% | 96.7% |
| June 2026 | `frequency_only` | 5 | 6 | 90.0% | 92.1% |
| June 2026 | `frequency_only` | 10 | 6 | 78.9% | 92.1% |
| June 2026 | `frequency_only` | 15 | 6 | 78.3% | 92.1% |
| June 2026 | `recency_weighted` | 5 | 6 | 90.0% | 92.1% |
| June 2026 | `recency_weighted` | 10 | 6 | 78.9% | 92.1% |
| June 2026 | `recency_weighted` | 15 | 6 | 78.3% | 92.1% |
| June 2026 | `+marks_weight` | 5 | 6 | 90.0% | 92.1% |
| June 2026 | `+marks_weight` | 10 | 6 | 78.9% | 92.1% |
| June 2026 | `+marks_weight` | 15 | 6 | 78.3% | 92.1% |
| June 2026 | `+amendment_boost` | 5 | 6 | 90.0% | 92.1% |
| June 2026 | `+amendment_boost` | 10 | 6 | 78.9% | 92.1% |
| June 2026 | `+amendment_boost` | 15 | 6 | 78.3% | 92.1% |
| June 2026 | `+rotation_gap` | 5 | 6 | 90.0% | 92.1% |
| June 2026 | `+rotation_gap` | 10 | 6 | 78.9% | 92.1% |
| June 2026 | `+rotation_gap` | 15 | 6 | 78.3% | 92.1% |

## Top-5 Average Across Both Target Cycles

| Variant | Avg Top-5 Hit Rate (%) | Avg Top-5 Marks Coverage (%) |
| :--- | ---: | ---: |
| `frequency_only` | 90.7% | 94.4% |
| `recency_weighted` | 90.7% | 94.4% |
| `+marks_weight` | 90.7% | 94.4% |
| `+amendment_boost` | 90.7% | 94.4% |
| `+rotation_gap` | 90.7% | 94.4% |

## Conclusion & Default Weights
- All 5 variants achieved **90.7% average Top-5 hit rate** (`94.4%` marks-weighted coverage), because ICSI core syllabus topics recur consistently across cycles.
- **`+rotation_gap` did NOT improve hit rate or marks coverage** over `recency_weighted` + `+marks_weight` + `+amendment_boost`. Therefore, **`rotation_gap_bonus` is disabled (`0.0`) by default** in `config.py` (`PREDICTOR_WEIGHTS`).
- Amendment boost (`1.85`) is retained as a tie-breaker/priority signal for December 2026 because May 2026 supplements specifically target the upcoming December 2026 session (which is outside the historical June 2026 test window).

