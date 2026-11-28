"""Formal Forward Validation Review Generator for LottoLab (Post-v0.5.2).

Reads the live immutable forward validation ledger (%LOCALAPPDATA%/LottoLab/data/lottolab.db),
verifies scientific audit invariants, computes exact hypergeometric theoretical baselines,
10,000-resample paired bootstrap 95% confidence intervals, exact permutation / z-test p-values,
and rolling 25-draw chunk stability.

Strictly respects FORWARD_VALIDATION_PROTOCOL.md:
- Independent evaluation per (GAME x MODEL_ID x MODEL_VERSION)
- No cross-game pooling
- Zero mutation of frozen models or ledger records
"""
from __future__ import annotations
import json
import math
import random
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.config import GAMES
from lotto_lab.paths import PATHS
from ops.forward_ops import ForwardOps, VN_TZ

GAME_HYPERGEOM = {
    "power_645": (45, 6, 6),  # N, K, n
    "power_655": (55, 6, 6),
    "power_535": (35, 5, 5),
}


def exact_hypergeom_pmf(N: int, K: int, n: int, k: int) -> float:
    if k < 0 or k > min(K, n) or (n - k) > (N - K):
        return 0.0
    return (math.comb(K, k) * math.comb(N - K, n - k)) / math.comb(N, n)


def theoretical_stats(game_key: str) -> Dict[str, Any]:
    N, K, n = GAME_HYPERGEOM[game_key]
    mu = n * K / N
    var = n * (K / N) * ((N - K) / N) * ((N - n) / (N - 1))
    pmf = {k: exact_hypergeom_pmf(N, K, n, k) for k in range(n + 1)}
    return {
        "N": N, "K": K, "n": n,
        "mean": mu,
        "variance": var,
        "std": math.sqrt(var),
        "pmf": pmf,
        "p_ge_2": sum(pmf[k] for k in range(2, n + 1)),
        "p_ge_3": sum(pmf[k] for k in range(3, n + 1)),
    }


def paired_bootstrap_ci(deltas: List[float], resamples: int = 10000, seed: int = 20261126) -> Tuple[float, float, float]:
    n = len(deltas)
    if n == 0:
        return 0.0, 0.0, 0.0
    mean_d = sum(deltas) / n
    rng = random.Random(seed)
    boots = [sum(rng.choices(deltas, k=n)) / n for _ in range(resamples)]
    boots.sort()
    return mean_d, boots[int(resamples * 0.025)], boots[int(resamples * 0.975)]


def monte_carlo_exact_pvalue(game_key: str, n_draws: int, observed_mean: float, sims: int = 50000, seed: int = 20261126) -> Tuple[float, float]:
    """Computes empirical one-sided (upper) and two-sided p-values by simulating exact hypergeometric draws."""
    if n_draws == 0:
        return 1.0, 1.0
    th = theoretical_stats(game_key)
    mu = th["mean"]
    ks = list(th["pmf"].keys())
    weights = [th["pmf"][k] for k in ks]
    rng = random.Random(seed)

    obs_dev = abs(observed_mean - mu)
    ge_upper = 0
    ge_two = 0
    for _ in range(sims):
        sim_mean = sum(rng.choices(ks, weights=weights, k=n_draws)) / n_draws
        if sim_mean >= observed_mean - 1e-12:
            ge_upper += 1
        if abs(sim_mean - mu) >= obs_dev - 1e-12:
            ge_two += 1
    return (ge_upper + 1) / (sims + 1), (ge_two + 1) / (sims + 1)


def classify_verdict(n_draws: int, ci_low: float, ci_high: float, p_two: float) -> str:
    if n_draws < 25:
        return "BELOW_MILESTONE_25_INSUFFICIENT_SAMPLE"
    if n_draws < 50:
        return "INTERIM_SANITY_ONLY_BELOW_50"
    if ci_low > 0 and p_two < 0.05:
        return "CANDIDATE_POSITIVE_SIGNAL_REQUIRES_CONFIRMATION"
    if ci_high < 0 and p_two < 0.05:
        return "UNDERPERFORMS_RANDOM_BASELINE"
    return "NO_STATISTICALLY_SIGNIFICANT_EDGE_OVER_RANDOM"


def generate_formal_review(db_path: Path | None = None) -> Dict[str, Any]:
    ops = ForwardOps(db_path=db_path)
    audit_ok = ops.audit()
    vn_now = datetime.now(VN_TZ)

    report: Dict[str, Any] = {
        "generated_at_vn": vn_now.isoformat(),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_id": ops.plan.get("protocol_id", "forward-v1"),
        "forward_plan_sha256": ops.plan_hash,
        "audit_passed": audit_ok,
        "benchmark_disclaimer": "THIS REVIEW MEASURES FORWARD OUT-OF-SAMPLE NUMBER MATCHES ONLY; NOT EXPECTED MONETARY RETURN.",
        "games": {}
    }

    with ops.db.connect() as con:
        for game_key in ["power_535", "power_655", "power_645"]:
            cfg = GAMES[game_key]
            th = theoretical_stats(game_key)
            game_entry: Dict[str, Any] = {
                "game_name": cfg.name,
                "theoretical": {
                    "mean_hits": round(th["mean"], 6),
                    "std_hits": round(th["std"], 6),
                    "p_ge_2": round(th["p_ge_2"], 6),
                    "p_ge_3": round(th["p_ge_3"], 6),
                },
                "models": {}
            }

            for m_cfg in ops.plan.get("games", {}).get(game_key, []):
                m_id, m_ver = m_cfg["model_id"], m_cfg["model_version"]
                rows = con.execute(
                    """SELECT ledger_id, target_draw, numbers_json, dataset_sha256, status, evaluated_hits
                       FROM prediction_ledger
                       WHERE game=? AND model_id=? AND model_version=?
                       ORDER BY target_draw ASC, ledger_id ASC""",
                    (game_key, m_id, m_ver)
                ).fetchall()

                evals = [dict(r) for r in rows if r["status"] == "EVALUATED" and r["evaluated_hits"] is not None]
                pending = [dict(r) for r in rows if r["status"] == "PENDING_RESULT"]
                hits = [r["evaluated_hits"] for r in evals]
                n = len(hits)
                deltas = [h - th["mean"] for h in hits]

                mean_h = (sum(hits) / n) if n else 0.0
                mean_d, ci_low, ci_high = paired_bootstrap_ci(deltas, resamples=10000, seed=42)
                se = th["std"] / math.sqrt(n) if n else 1.0
                z_score = (mean_h - th["mean"]) / se if n else 0.0
                p_upper, p_two = monte_carlo_exact_pvalue(game_key, n, mean_h, sims=50000, seed=42)

                rate_2plus = sum(1 for h in hits if h >= 2) / n if n else 0.0
                rate_3plus = sum(1 for h in hits if h >= 3) / n if n else 0.0

                # Rolling chunks of 25 draws
                chunks = []
                chunk_size = 25
                for start in range(0, n, chunk_size):
                    sub = evals[start:start + chunk_size]
                    if len(sub) < 10:
                        continue
                    sub_hits = [x["evaluated_hits"] for x in sub]
                    sub_mean = sum(sub_hits) / len(sub_hits)
                    chunks.append({
                        "chunk_index": len(chunks) + 1,
                        "n": len(sub_hits),
                        "from": sub[0]["target_draw"][:16],
                        "to": sub[-1]["target_draw"][:16],
                        "mean_hits": round(sub_mean, 4),
                        "delta": round(sub_mean - th["mean"], 4),
                        "max_hit": max(sub_hits)
                    })

                verdict = classify_verdict(n, ci_low, ci_high, p_two)
                best_hit = max(hits) if hits else 0
                best_draws = [r["target_draw"][:16] for r in evals if r["evaluated_hits"] == best_hit]

                game_entry["models"][f"{m_id}:{m_ver}"] = {
                    "evaluated_draws": n,
                    "pending_draws": len(pending),
                    "unique_datasets": len({r["dataset_sha256"] for r in evals}),
                    "unique_predictions": len({r["numbers_json"] for r in evals}),
                    "date_range": [evals[0]["target_draw"][:16], evals[-1]["target_draw"][:16]] if evals else [],
                    "mean_hits": round(mean_h, 4),
                    "delta_vs_random": round(mean_d, 4),
                    "bootstrap_95_ci": [round(ci_low, 4), round(ci_high, 4)],
                    "z_score": round(z_score, 3),
                    "mc_p_upper": round(p_upper, 4),
                    "mc_p_two_sided": round(p_two, 4),
                    "hit_distribution": {str(k): v for k, v in sorted(Counter(hits).items())},
                    "rate_2plus": round(rate_2plus, 4),
                    "rate_3plus": round(rate_3plus, 4),
                    "max_hit": best_hit,
                    "best_draws": best_draws[:5],
                    "rolling_25_chunks": chunks,
                    "milestone_25_reached": n >= 25,
                    "milestone_50_reached": n >= 50,
                    "verdict": verdict
                }

            report["games"][game_key] = game_entry

    return report


def render_markdown(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# LottoLab v0.5.2 — Formal Forward Validation Review")
    lines.append("")
    lines.append(f"- **Generated (Asia/Ho_Chi_Minh):** `{report['generated_at_vn']}`")
    lines.append(f"- **Protocol ID:** `{report['protocol_id']}`")
    lines.append(f"- **Frozen Plan SHA-256:** `{report['forward_plan_sha256']}`")
    lines.append(f"- **Scientific Audit Gate:** `{'FORWARD_LEDGER_AUDIT_OK' if report['audit_passed'] else 'AUDIT_FAILED'}`")
    lines.append(f"- **Disclaimer:** *{report['benchmark_disclaimer']}*")
    lines.append("")
    lines.append("---")
    lines.append("")

    for game_key, g in report["games"].items():
        th = g["theoretical"]
        first_m = next(iter(g["models"].values()))
        n = first_m["evaluated_draws"]
        badge = "FORMAL REVIEW ELIGIBLE (≥ 50 draws)" if n >= 50 else ("INTERIM SANITY (25–49 draws)" if n >= 25 else "PRE-MILESTONE (< 25 draws)")
        lines.append(f"## {g['game_name']} (`{game_key}`) — {badge}")
        lines.append(
            f"- **Theoretical Random Baseline (Hypergeometric):** Mean = `{th['mean_hits']:.4f}`, "
            f"Std = `{th['std_hits']:.4f}`, P(≥2) = `{th['p_ge_2']*100:.2f}%`, P(≥3) = `{th['p_ge_3']*100:.2f}%`"
        )
        lines.append("")
        lines.append("| Model | n | Pending | Mean Hits | Delta | 95% Bootstrap CI | z-score | Exact MC p (2-sided) | ≥2 Rate (Model/Theo) | ≥3 Rate (Model/Theo) | Verdict |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |")
        for m_key, m in g["models"].items():
            ci_str = f"[{m['bootstrap_95_ci'][0]:+.4f}, {m['bootstrap_95_ci'][1]:+.4f}]"
            r2 = f"{m['rate_2plus']*100:.2f}% / {th['p_ge_2']*100:.2f}%"
            r3 = f"{m['rate_3plus']*100:.2f}% / {th['p_ge_3']*100:.2f}%"
            lines.append(
                f"| `{m_key}` | {m['evaluated_draws']} | {m['pending_draws']} | **{m['mean_hits']:.4f}** | "
                f"{m['delta_vs_random']:+.4f} | `{ci_str}` | `{m['z_score']:+.2f}` | `{m['mc_p_two_sided']:.4f}` | "
                f"{r2} | {r3} | `{m['verdict']}` |"
            )
        lines.append("")

        for m_key, m in g["models"].items():
            dist_str = ", ".join(f"{k} hits: {v}" for k, v in m["hit_distribution"].items())
            lines.append(f"### `{m_key}` Details")
            lines.append(f"- **Window:** `{m['date_range'][0]}` → `{m['date_range'][1]}` ({m['evaluated_draws']} draws, {m['unique_datasets']} unique training snapshots, {m['unique_predictions']} unique tickets)")
            lines.append(f"- **Distribution:** {dist_str} | **Max hit:** `{m['max_hit']}` ({', '.join(m['best_draws'])})")
            if m["rolling_25_chunks"]:
                lines.append("")
                lines.append("| Chunk | n | Date Window | Mean Hits | Delta vs Random | Max Hit |")
                lines.append("| :---: | :---: | :--- | :---: | :---: | :---: |")
                for c in m["rolling_25_chunks"]:
                    lines.append(f"| #{c['chunk_index']} | {c['n']} | `{c['from']}` → `{c['to']}` | {c['mean_hits']:.4f} | {c['delta']:+.4f} | {c['max_hit']} |")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def main():
    report = generate_formal_review()
    md = render_markdown(report)
    date_tag = datetime.now(VN_TZ).strftime("%Y-%m-%d")

    out_paths = [
        PATHS.reports_dir / f"FORMAL_FORWARD_REVIEW_{date_tag}.md",
        ROOT / "evaluation" / f"FORMAL_FORWARD_REVIEW_{date_tag}.md",
    ]
    json_paths = [
        PATHS.reports_dir / f"formal_forward_review_{date_tag}.json",
        ROOT / "evaluation" / f"formal_forward_review_{date_tag}.json",
    ]

    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md, encoding="utf-8")
    for p in json_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Saved Formal Review Markdown to: {out_paths[0]} and {out_paths[1]}")
    print(f"Saved Formal Review JSON to: {json_paths[0]}")
    print("\n=== SUMMARY ===")
    for gk, g in report["games"].items():
        for mk, m in g["models"].items():
            print(f"  {gk} | {mk}: n={m['evaluated_draws']} mean={m['mean_hits']:.4f} delta={m['delta_vs_random']:+.4f} CI95={m['bootstrap_95_ci']} p={m['mc_p_two_sided']:.4f} -> {m['verdict']}")


if __name__ == "__main__":
    main()
