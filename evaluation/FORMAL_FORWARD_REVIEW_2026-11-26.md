# LottoLab v0.5.2 — Formal Forward Validation Review

- **Generated (Asia/Ho_Chi_Minh):** `2026-11-26T23:05:23.558239+07:00`
- **Protocol ID:** `forward-v1`
- **Frozen Plan SHA-256:** `343ce426abc429a30cf2546a1356b8d0d029caabdbf89aa905b7e570a58a2454`
- **Scientific Audit Gate:** `FORWARD_LEDGER_AUDIT_OK`
- **Disclaimer:** *THIS REVIEW MEASURES FORWARD OUT-OF-SAMPLE NUMBER MATCHES ONLY; NOT EXPECTED MONETARY RETURN.*

---

## Lotto 5/35 (`power_535`) — FORMAL REVIEW ELIGIBLE (≥ 50 draws)
- **Theoretical Random Baseline (Hypergeometric):** Mean = `0.7143`, Std = `0.7350`, P(≥2) = `13.89%`, P(≥3) = `1.39%`

| Model | n | Pending | Mean Hits | Delta | 95% Bootstrap CI | z-score | Exact MC p (2-sided) | ≥2 Rate (Model/Theo) | ≥3 Rate (Model/Theo) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `frequency_shrinkage_v1:1.0` | 94 | 0 | **0.7660** | +0.0517 | `[-0.0973, +0.2006]` | `+0.68` | `0.5258` | 13.83% / 13.89% | 2.13% / 1.39% | `NO_STATISTICALLY_SIGNIFICANT_EDGE_OVER_RANDOM` |
| `recency_weighted_v1:1.0` | 94 | 0 | **0.7660** | +0.0517 | `[-0.0866, +0.1900]` | `+0.68` | `0.5258` | 14.89% / 13.89% | 0.00% / 1.39% | `NO_STATISTICALLY_SIGNIFICANT_EDGE_OVER_RANDOM` |

### `frequency_shrinkage_v1:1.0` Details
- **Window:** `2026-10-10T13:00` → `2026-11-26T21:00` (94 draws, 47 unique training snapshots, 10 unique tickets)
- **Distribution:** 0 hits: 37, 1 hits: 44, 2 hits: 11, 3 hits: 2 | **Max hit:** `3` (2026-10-27T21:00, 2026-11-16T13:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 25 | `2026-10-10T13:00` → `2026-10-23T13:00` | 0.6800 | -0.0343 | 2 |
| #2 | 25 | `2026-10-23T21:00` → `2026-11-04T21:00` | 0.8000 | +0.0857 | 3 |
| #3 | 25 | `2026-11-05T13:00` → `2026-11-17T13:00` | 0.8800 | +0.1657 | 3 |
| #4 | 19 | `2026-11-17T21:00` → `2026-11-26T21:00` | 0.6842 | -0.0301 | 2 |

### `recency_weighted_v1:1.0` Details
- **Window:** `2026-10-10T13:00` → `2026-11-26T21:00` (94 draws, 47 unique training snapshots, 28 unique tickets)
- **Distribution:** 0 hits: 36, 1 hits: 44, 2 hits: 14 | **Max hit:** `2` (2026-10-14T13:00, 2026-10-14T21:00, 2026-10-15T13:00, 2026-10-23T13:00, 2026-10-26T13:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 25 | `2026-10-10T13:00` → `2026-10-23T13:00` | 0.7200 | +0.0057 | 2 |
| #2 | 25 | `2026-10-23T21:00` → `2026-11-04T21:00` | 1.0000 | +0.2857 | 2 |
| #3 | 25 | `2026-11-05T13:00` → `2026-11-17T13:00` | 0.7600 | +0.0457 | 2 |
| #4 | 19 | `2026-11-17T21:00` → `2026-11-26T21:00` | 0.5263 | -0.1880 | 2 |

---

## Power 6/55 (`power_655`) — PRE-MILESTONE (< 25 draws)
- **Theoretical Random Baseline (Hypergeometric):** Mean = `0.6545`, Std = `0.7274`, P(≥2) = `12.30%`, P(≥3) = `1.33%`

| Model | n | Pending | Mean Hits | Delta | 95% Bootstrap CI | z-score | Exact MC p (2-sided) | ≥2 Rate (Model/Theo) | ≥3 Rate (Model/Theo) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `frequency_shrinkage_v1:1.0` | 21 | 0 | **0.5714** | -0.0831 | `[-0.3212, +0.1550]` | `-0.52` | `0.6553` | 4.76% / 12.30% | 0.00% / 1.33% | `BELOW_MILESTONE_25_INSUFFICIENT_SAMPLE` |
| `recency_weighted_v1:1.0` | 21 | 0 | **0.3333** | -0.3212 | `[-0.5117, -0.1307]` | `-2.02` | `0.0473` | 0.00% / 12.30% | 0.00% / 1.33% | `BELOW_MILESTONE_25_INSUFFICIENT_SAMPLE` |

### `frequency_shrinkage_v1:1.0` Details
- **Window:** `2026-10-10T18:00` → `2026-11-26T18:00` (21 draws, 21 unique training snapshots, 2 unique tickets)
- **Distribution:** 0 hits: 10, 1 hits: 10, 2 hits: 1 | **Max hit:** `2` (2026-11-05T18:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 21 | `2026-10-10T18:00` → `2026-11-26T18:00` | 0.5714 | -0.0831 | 2 |

### `recency_weighted_v1:1.0` Details
- **Window:** `2026-10-10T18:00` → `2026-11-26T18:00` (21 draws, 21 unique training snapshots, 17 unique tickets)
- **Distribution:** 0 hits: 14, 1 hits: 7 | **Max hit:** `1` (2026-10-15T18:00, 2026-10-17T18:00, 2026-10-24T18:00, 2026-10-27T18:00, 2026-10-31T18:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 21 | `2026-10-10T18:00` → `2026-11-26T18:00` | 0.3333 | -0.3212 | 1 |

---

## Mega 6/45 (`power_645`) — PRE-MILESTONE (< 25 draws)
- **Theoretical Random Baseline (Hypergeometric):** Mean = `0.8000`, Std = `0.7839`, P(≥2) = `17.53%`, P(≥3) = `2.38%`

| Model | n | Pending | Mean Hits | Delta | 95% Bootstrap CI | z-score | Exact MC p (2-sided) | ≥2 Rate (Model/Theo) | ≥3 Rate (Model/Theo) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `frequency_shrinkage_v1:1.0` | 19 | 0 | **1.0000** | +0.2000 | `[-0.2211, +0.6211]` | `+1.11` | `0.3013` | 26.32% / 17.53% | 10.53% / 2.38% | `BELOW_MILESTONE_25_INSUFFICIENT_SAMPLE` |
| `recency_weighted_v1:1.0` | 19 | 0 | **0.4211** | -0.3789 | `[-0.6421, -0.1158]` | `-2.11` | `0.0373` | 5.26% / 17.53% | 0.00% / 2.38% | `BELOW_MILESTONE_25_INSUFFICIENT_SAMPLE` |

### `frequency_shrinkage_v1:1.0` Details
- **Window:** `2026-10-11T18:00` → `2026-11-25T18:00` (19 draws, 19 unique training snapshots, 2 unique tickets)
- **Distribution:** 0 hits: 7, 1 hits: 7, 2 hits: 3, 3 hits: 2 | **Max hit:** `3` (2026-10-21T18:00, 2026-11-15T18:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 19 | `2026-10-11T18:00` → `2026-11-25T18:00` | 1.0000 | +0.2000 | 3 |

### `recency_weighted_v1:1.0` Details
- **Window:** `2026-10-11T18:00` → `2026-11-25T18:00` (19 draws, 19 unique training snapshots, 12 unique tickets)
- **Distribution:** 0 hits: 12, 1 hits: 6, 2 hits: 1 | **Max hit:** `2` (2026-11-15T18:00)

| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |
| :---: | :---: | :--- | :---: | :---: | :---: |
| #1 | 19 | `2026-10-11T18:00` → `2026-11-25T18:00` | 0.4211 | -0.3789 | 2 |

---
