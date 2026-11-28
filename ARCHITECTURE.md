# LottoLab Architecture — v0.3.0 Statistical Research Lab

## 1. System Overview

LottoLab is an independent, clean-room statistical research platform built entirely with the Python Standard Library and Tkinter on Windows. It contains no proprietary code, third-party libraries, or reverse-engineered binaries.

```
+--------------------------------------------------------------------------+
|                              Tkinter GUI                                 |
| (Dashboard, Provenance, Randomness, Pattern Lab, Model Research, EV ...) |
+------------------------------------+-------------------------------------+
                                     |
+------------------------------------+-------------------------------------+
|                     Statistical Analytics Engine                         |
|  * DiagnosticsSuite (12 tests, Holm-Bonferroni, effect sizes)            |
|  * Monte Carlo Randomness Lab (synthetic lottery envelopes)              |
|  * Pattern Falsification Lab (walk-forward heuristic testing)            |
|  * Nested Walk-Forward Research Engine (zero-leakage parameter tuning)   |
|  * Exact Combinatorics & EV (math.comb, tax, jackpot splits)             |
|  * Coverage V3 Optimizer & Portfolio Comparison                          |
|  * Research Critic (rule-based methodological auditor)                   |
|  * CanvasChart Engine (pure Tkinter rendering)                           |
+------------------------------------+-------------------------------------+
                                     |
+------------------------------------+-------------------------------------+
|                      Data Provenance & Providers                         |
|  * Providers (CommunityMirrorProvider, LocalFileProvider, Official)      |
|  * Reconciliation (independence_group check, conflict quarantine)       |
+------------------------------------+-------------------------------------+
                                     |
+------------------------------------+-------------------------------------+
|                  SQLite Database (WAL Mode, Schema v3)                   |
|  * draw_observations (multi-source observations)                         |
|  * prediction_ledger (SHA-256 chained, immutable predictions)            |
|  * research_experiments (append-only false discovery registry)          |
|  * research_models & research_protocols                                  |
+--------------------------------------------------------------------------+
```

## 2. Model Status Lifecycle

Models adhere strictly to a scientific state machine:
- `DEMO`: Baseline or pedagogical heuristics (`balanced-v0.1`). Explicitly labeled with no proven predictive edge.
- `RESEARCH`: Model families undergoing historical exploration (`frequency_shrinkage_v1`, `recency_weighted_v1`, etc.).
- `CANDIDATE`: Models that pass conservative pre-registered historical criteria.
- `FORWARD_VALIDATION`: Pre-registered models logged into the prediction ledger prior to draw occurrence, awaiting out-of-sample forward evaluation.
- `REJECTED`: Models whose performance confidence intervals fall below random expectation.

## 3. Methodological Guardrails

1. **Anti-Leakage Principle:** Nested walk-forward parameter selection uses strictly inner windows ($t < T$). Mutating future draws does not alter past predictions.
2. **False Discovery Accounting:** All research runs are logged append-only into `research_experiments` with SHA-256 chaining. Failed attempts cannot be purged.
3. **Effect Size Over Pure p-Values:** Tests report Cramer's V, Cohen's d, and entropy deficits alongside Holm-Bonferroni adjusted p-values.
4. **Epistemic Humility:** Negative controls (`FIXED_TICKET_CONTROL`, `HASH_RANDOM_CONTROL`) continuously guard against methodology artifacts.
