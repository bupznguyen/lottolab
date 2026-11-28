# LottoLab v0.5.0 — Statistical Research Lab

[![CI](https://github.com/bupznguyen/lottolab/actions/workflows/ci.yml/badge.svg)](https://github.com/bupznguyen/lottolab/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](./LICENSE)

LottoLab is a clean-room, open-source statistical research and auditing desktop application designed to rigorously test lottery randomness, falsify folk heuristics, evaluate expected value, and audit predictive claims against strict mathematical baselines.

## Productization & Trusted Distribution (v0.5.0)

- **Dedicated Windows Installer (`LottoLab-Setup-v0.5.0-x64.exe`):** Streamlined setup wizard installing to `%LOCALAPPDATA%\Programs\LottoLab` with Start Menu integration and optional Desktop shortcut.
- **Standalone Portable Distribution:** Zero-install archive (`LottoLab-v0.5.0-win-x64.zip`) with isolated local storage (`portable.flag`).
- **Research Data Preservation:** User databases, backups, logs, prediction ledgers, and forward evaluations in `%LOCALAPPDATA%\LottoLab` are preserved across upgrades and uninstalls.
- **Downgrade Guard & Schema Integrity:** Prevents older application binaries from silently corrupting or modifying newer schema versions (`DATABASE_CREATED_BY_NEWER_VERSION`).
- **Cryptographic Release Verification & Deterministic Source Manifest:** Release identity (`release_id`) and file-by-file inventories (`release-manifest-v2.json`, `build/source-manifest.json`).
- **Manual Update Check Pipeline:** Policy enforces manual verification only; automatic execution of unsigned updates is strictly rejected.
- **Zero Telemetry Policy:** `TELEMETRY = NONE`. Zero analytics, tracking, or network transmission of user data.
- **100% Frozen Scientific Research Core:** Verified against `release/research_core_manifest.json`.

> [!NOTE]
> **Windows Security & SmartScreen Notice:**
> Because official Authenticode code-signing certificates require organizational identity verification, public builds without hardware-token Authenticode signatures are distributed unsigned. As a result, Windows SmartScreen or Defender may display reputation warnings on initial launch. Detailed user instructions are available in [docs/QUICK_START.md](docs/QUICK_START.md).

## Epistemic Principles & Scientific Disclaimers

> [!IMPORTANT]
> **Lottery draws are designed as independent, identically distributed (IID) pseudo-random events.**  
> - Historical frequency, gaps, or folk patterns do not establish guaranteed future predictive advantage.  
> - A strategy that appears to outperform random expectation in sample data is almost certainly the result of chance, multiple testing inflation, overfitting, or dataset artifacts.  
> - True scientific evidence requires pre-registered, immutable forward out-of-sample validation.

### Statutory Tax Semantics & Legal Disclosure
> [!NOTE]
> Current configured Vietnam lottery tax policy applies a 10% tax rate to taxable lottery winnings above 20,000,000 VND per lottery ticket in one drawing, subject to the configured policy effective date (Decree 253/2026/NĐ-CP effective from 01/07/2026).
>
> This is an informational calculation, not tax/legal advice.

## Key Features in v0.3.2

1. **Statistical Diagnostics Engine:**
   - 12 comprehensive tests: Number frequency uniformity (Chi-square & Cramer's V), draw sums, odd/even, low/high, consecutive overlaps, recurrence gaps, lag-1 serial autocorrelation, Wald-Wolfowitz runs test, Shannon entropy, pair co-occurrences, sorted positions, and rolling Chi-square.
   - Holm-Bonferroni Family-Wise Error Rate (FWER) step-down adjustments.
   - Effect size reporting (Cohen's d, Cramer's V, entropy deficits) to avoid confusing tiny sample variances with practical anomalies.

2. **Monte Carlo Randomness Lab:**
   - Generates up to 10,000 synthetic IID lottery histories to construct empirical envelopes (95% random bounds).
   - Verifies whether empirical clusters (hottest balls, longest absence streaks, overlap streaks) are normal random variation, disproving the Gambler's Fallacy.

3. **Pattern Falsification Lab:**
   - Strict walk-forward falsification of common lottery strategies: Hot numbers, Cold numbers, Overdue numbers, Avoid recent winners, Repeat recent winners, Odd/even balance, Low/high balance, Pair recurrence.
   - Explicit verdicts: `NO_DETECTED_EDGE`, `HISTORICAL_EDGE_CANDIDATE`, `UNDERPERFORMS_RANDOM`.

4. **Limited Research Model Tournament:**
   - Exactly 5 explainable statistical models:
     1. `frequency_shrinkage_v1` (James-Stein empirical Bayes shrinkage toward uniform)
     2. `recency_weighted_v1` (Exponential decay recency weighting)
     3. `gap_hazard_v1` (Parametric gap recurrence hazard)
     4. `pair_regularized_v1` (L2 regularized pair co-occurrence)
     5. `hybrid_regularized_v1` (Regularized linear Borda ensemble)
   - Nested walk-forward parameter optimization with zero future leakage.
   - Complexity penalties and full accounting of model complexity, parameter counts, and feature counts.

5. **False Discovery Protection & Research Registry:**
   - Append-only SQLite ledger (`research_experiments`) with SHA-256 cryptographic chaining.
   - Comprehensive accounting: tracks every exploratory attempt in `evaluation/research_registry.json`. Failed experiments cannot be purged.

6. **True Forward Prediction Mode:**
   - Logs immutable predictions for future, un-drawn games into the `prediction_ledger` marked as `PENDING_RESULT`.
   - Once the draw is imported, automatically evaluates matches and updates state to `EVALUATED`.

7. **Exact Combinatorics & Expected Value (EV):**
   - Exact combinatorial probabilities using `math.comb` and exact Fraction arithmetic.
   - Fully supports Mega 6/45, Power 6/55, and Lotto 5/35 (`LOTTO_535_CURRENT_2026`).
   - Models statutory ticket-level personal income tax (10% on ticket winnings exceeding 20M VND in one draw).
   - Distinguishes normal draw EV from rollover share-draw modes (`JACKPOT_SHARE_DRAW` guard).

8. **Coverage Optimizer V3 & Portfolio Comparison:**
   - Multi-objective greedy ticket diversification optimizing unique ball count, pair coverage, and minimum Jaccard overlap.
   - Portfolio comparison: Random vs Balanced vs Coverage V3.
   - Explicit note: *Diversification alters overlap across tickets; it does not change the winning probability of any single ticket.*

9. **Deterministic Research Critic:**
   - Automated methodological referee flagging overfit risk, multiple-testing hazards, sample size insufficiency, and methodology failures.

10. **Pure Tkinter Canvas Chart Engine:**
    - Zero external dependencies (no matplotlib/pandas/numpy).
    - Custom Canvas charts for bar charts, line plots, histograms, and confidence interval bands.

## Launching LottoLab

```bat
START_WINDOWS.bat
```

Or via CLI:

```bat
python main.py
```

## Running Automated Tests

```bat
RUN_ALL_TESTS.bat
```

## Running Verification Commands

Source verification:
```bat
python main.py --self-test
python main.py --release-check
```

Packaged standalone verification:
```bat
dist\LottoLab\LottoLab.exe --self-test
dist\LottoLab\LottoLab.exe --release-check
```
