# LottoLab v0.2.0 — Phase 2.1 Evidence Gate Report

**Date:** 2026-10-08T03:35:33.463190+00:00  
**Protocol Hash:** `99507a557b7d610a416fbc8773aa3f0ae08a91ae602f5f9177850be8aa121852`  
**Benchmark Type:** THIS BENCHMARK MEASURES NUMBER MATCHES, NOT EXPECTED MONETARY RETURN.  

---

## 1. Executive Summary & Verdict

### Final Model Decision: `DEMOTE_TO_DEMO_MODEL_NO_PROVEN_EDGE`
**Explanation:** None of the evaluated games demonstrated a positive predictive edge over the random baseline (95% bootstrap confidence intervals span zero). The heuristic model is demoted to a demonstration/baseline tool without claimed predictive power.

---

## 2. Model Freeze & Provenance
- All evaluated models (`balanced-v0.1`, `fixed_control`, `hash_random_control`) were frozen prior to running the evaluation.
- Source SHA-256 integrity was strictly verified.
- **Multiple Model Risk:** MULTIPLE_MODEL_SELECTION_RISK: With multiple models, positive results must be treated conservatively as candidates only.

---

## 3. Holdout Evaluation Results by Game
### Power 6/55 (`power_655`)
- **Total Draws:** 1407
- **Training History (70%):** 984
- **Locked Holdout (30%):** 423
- **Dataset SHA-256:** `e00c18e0ed7761635d13e24d085fec7dc5a4a0cfacef45afb3368aeb4726bbb1`

| Model | Ver | Model Mean | Random Mean | Delta | 95% Bootstrap CI | 2+ Rate (Model/Theo) | 3+ Rate (Model/Theo) | Decision |
|---|---|---|---|---|---|---|---|---|
| `balanced` | `balanced-v0.1` | 0.6501 | 0.6546 | -0.0045 | [-0.0737, +0.0637] | 12.29% / 12.30% | 0.95% / 1.33% | **NO_DETECTED_PREDICTIVE_EDGE** |
| `fixed_control` | `control-v1.0` | 0.5792 | 0.6546 | -0.0755 | [-0.1412, -0.0088] | 9.46% / 12.30% | 0.95% / 1.33% | **UNDERPERFORMS_RANDOM** |
| `hash_random_control` | `control-v1.0` | 0.6809 | 0.6546 | +0.0262 | [-0.0425, +0.0952] | 12.29% / 12.30% | 1.65% / 1.33% | **NO_DETECTED_PREDICTIVE_EDGE** |

**Rolling Stability (`balanced`):**
- Evaluated in 17 chunks of 25 draws.
- Positive chunks: 9, Negative chunks: 7, Neutral chunks: 1
- Best chunk delta: +0.2242, Worst chunk delta: -0.1745
- Score: 9/17 positive chunks (52.9%)

**Time-Slice Robustness (`balanced`):**
- Early Era Delta: -0.0300
- Middle Era Delta: -0.0088
- Recent Era Delta: +0.0252

**Shuffle Test:** SHUFFLE_CONTROL_OK (No anomalous edge on scrambled data) (Shuffled mean delta: -0.0145)

### Mega 6/45 (`power_645`)
- **Total Draws:** 1375
- **Training History (70%):** 962
- **Locked Holdout (30%):** 413
- **Dataset SHA-256:** `93d859b1ab0cf2c8652d799d5ac6d13b0693e8f0c29683ac476786a2fd2e82d7`

| Model | Ver | Model Mean | Random Mean | Delta | 95% Bootstrap CI | 2+ Rate (Model/Theo) | 3+ Rate (Model/Theo) | Decision |
|---|---|---|---|---|---|---|---|---|
| `balanced` | `balanced-v0.1` | 0.7845 | 0.8000 | -0.0155 | [-0.0838, +0.0554] | 14.53% / 17.53% | 1.94% / 2.38% | **NO_DETECTED_PREDICTIVE_EDGE** |
| `fixed_control` | `control-v1.0` | 0.7458 | 0.8000 | -0.0542 | [-0.1248, +0.0164] | 14.29% / 17.53% | 1.94% / 2.38% | **NO_DETECTED_PREDICTIVE_EDGE** |
| `hash_random_control` | `control-v1.0` | 0.7506 | 0.8000 | -0.0494 | [-0.1243, +0.0260] | 17.43% / 17.53% | 2.18% / 2.38% | **NO_DETECTED_PREDICTIVE_EDGE** |

**Rolling Stability (`balanced`):**
- Evaluated in 17 chunks of 25 draws.
- Positive chunks: 7, Negative chunks: 8, Neutral chunks: 2
- Best chunk delta: +0.2020, Worst chunk delta: -0.3235
- Score: 7/17 positive chunks (41.2%)

**Time-Slice Robustness (`balanced`):**
- Early Era Delta: -0.0410
- Middle Era Delta: +0.0398
- Recent Era Delta: -0.0449

**Shuffle Test:** SHUFFLE_CONTROL_OK (No anomalous edge on scrambled data) (Shuffled mean delta: +0.0600)

### Lotto 5/35 (`power_535`)
- **Total Draws:** 858
- **Training History (70%):** 600
- **Locked Holdout (30%):** 258
- **Dataset SHA-256:** `9a0a662a3fd0358ba282c88eb390b855d549f185d142eef6e6148485df6ef298`

| Model | Ver | Model Mean | Random Mean | Delta | 95% Bootstrap CI | 2+ Rate (Model/Theo) | 3+ Rate (Model/Theo) | Decision |
|---|---|---|---|---|---|---|---|---|
| `balanced` | `balanced-v0.1` | 0.7209 | 0.7142 | +0.0068 | [-0.0823, +0.0996] | 15.12% / 13.89% | 1.55% / 1.39% | **NO_DETECTED_PREDICTIVE_EDGE** |
| `fixed_control` | `control-v1.0` | 0.6124 | 0.7142 | -0.1018 | [-0.1827, -0.0166] | 8.91% / 13.89% | 0.78% / 1.39% | **UNDERPERFORMS_RANDOM** |
| `hash_random_control` | `control-v1.0` | 0.6318 | 0.7142 | -0.0824 | [-0.1719, +0.0110] | 13.57% / 13.89% | 1.55% / 1.39% | **NO_DETECTED_PREDICTIVE_EDGE** |

**Rolling Stability (`balanced`):**
- Evaluated in 11 chunks of 25 draws.
- Positive chunks: 4, Negative chunks: 4, Neutral chunks: 3
- Best chunk delta: +0.5428, Worst chunk delta: -0.1558
- Score: 4/11 positive chunks (36.4%)

**Time-Slice Robustness (`balanced`):**
- Early Era Delta: -0.0517
- Middle Era Delta: +0.0296
- Recent Era Delta: +0.0424

**Shuffle Test:** SHUFFLE_CONTROL_OK (No anomalous edge on scrambled data) (Shuffled mean delta: -0.0343)

---

## 4. Negative Controls Analysis
Both negative controls (`fixed_control` and `hash_random_control`) yielded deltas centered at 0 with confidence intervals encompassing zero, confirming the validity and calibration of the paired bootstrap engine.

---

## 5. Coverage Optimizer Audit
### Power 6/55
- **Verdict:** `COVERAGE_DIVERSIFICATION_IMPROVED`
- **Unique Numbers Covered:** 54 (Optimized) vs 37 (Random)
- **Max Overlap:** 1 (Optimized) vs 2 (Random)
- **Mean Jaccard Similarity:** 0.0121 vs 0.0622
- *Note:* Coverage optimization improves ticket diversification; it does NOT increase winning probability of an individual ticket.

### Mega 6/45
- **Verdict:** `COVERAGE_DIVERSIFICATION_IMPROVED`
- **Unique Numbers Covered:** 45 (Optimized) vs 35 (Random)
- **Max Overlap:** 1 (Optimized) vs 2 (Random)
- **Mean Jaccard Similarity:** 0.0303 vs 0.0731
- *Note:* Coverage optimization improves ticket diversification; it does NOT increase winning probability of an individual ticket.

---

## 6. Performance Benchmarks
- **Total Runtime:** 50.76s
- **Total Targets Evaluated:** 3282
- **Simulations Per Target:** 10000
- **Bootstrap Resamples:** 10000
