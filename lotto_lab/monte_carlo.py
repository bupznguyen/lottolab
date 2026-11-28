"""Monte Carlo Randomness Lab for LottoLab.

Simulates pure synthetic random lottery histories under the same rules
and compares empirical patterns against normal random variation.
"""
from __future__ import annotations
import math
import random
from collections import Counter
from typing import List, Dict, Any, Tuple

from .config import GAMES

def extract_patterns(draws: List[Dict[str, Any]], game_key: str) -> Dict[str, float]:
    """Computes key pattern statistics from a series of lottery draws."""
    cfg = GAMES[game_key]
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(draws)
    if n_draws == 0:
        return {}

    # 1. Longest absence streak (maximum gap)
    max_streak = 0
    for ball in range(1, maximum + 1):
        curr_streak = 0
        for d in draws:
            if ball in d["numbers"]:
                if curr_streak > max_streak:
                    max_streak = curr_streak
                curr_streak = 0
            else:
                curr_streak += 1
        if curr_streak > max_streak:
            max_streak = curr_streak

    # 2. Hottest and coldest number deviations from expected
    expected_freq = (n_draws * choose) / maximum
    counts = Counter()
    for d in draws:
        counts.update(d["numbers"])

    all_counts = [counts[n] for n in range(1, maximum + 1)]
    hottest_dev = max(all_counts) - expected_freq if all_counts else 0.0
    coldest_dev = expected_freq - min(all_counts) if all_counts else 0.0

    # 3. Maximum draw overlap streak (consecutive draws with >= 2 shared balls)
    overlap_streak = 0
    max_overlap_streak = 0
    for i in range(1, n_draws):
        prev_s = set(draws[i - 1]["numbers"])
        curr_s = set(draws[i]["numbers"])
        if len(prev_s.intersection(curr_s)) >= 2:
            overlap_streak += 1
            if overlap_streak > max_overlap_streak:
                max_overlap_streak = overlap_streak
        else:
            overlap_streak = 0

    # 4. Maximum rolling window frequency (in window of 30 draws)
    win_size = min(30, n_draws)
    max_rolling_count = 0
    for start in range(0, n_draws - win_size + 1, 5):
        w_counts = Counter()
        for d in draws[start : start + win_size]:
            w_counts.update(d["numbers"])
        top_w = max(w_counts.values(), default=0)
        if top_w > max_rolling_count:
            max_rolling_count = top_w

    return {
        "longest_absence_streak": float(max_streak),
        "hottest_number_deviation": float(hottest_dev),
        "coldest_number_deviation": float(coldest_dev),
        "max_draw_overlap_streak": float(max_overlap_streak),
        "max_rolling_30_frequency": float(max_rolling_count)
    }

def run_monte_carlo_lab(
    game_key: str,
    real_draws: List[Dict[str, Any]],
    simulations: int = 1000,
    seed: int = 42
) -> Dict[str, Any]:
    """Generates synthetic lottery histories and compares observed patterns against random envelopes."""
    cfg = GAMES[game_key]
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(real_draws)
    if n_draws < 10:
        return {"error": "Need at least 10 draws for Monte Carlo comparison."}

    observed = extract_patterns(real_draws, game_key)
    all_balls = list(range(1, maximum + 1))

    rng = random.Random(seed)
    metric_keys = list(observed.keys())
    sim_results = {k: [] for k in metric_keys}

    for _ in range(simulations):
        # Generate synthetic history
        syn_draws = [{"numbers": rng.sample(all_balls, choose)} for _ in range(n_draws)]
        syn_patterns = extract_patterns(syn_draws, game_key)
        for k in metric_keys:
            sim_results[k].append(syn_patterns[k])

    comparisons = {}
    for k in metric_keys:
        obs_val = observed[k]
        vals = sorted(sim_results[k])
        n_vals = len(vals)
        med = vals[n_vals // 2]
        p025 = vals[int(n_vals * 0.025)]
        p975 = vals[int(n_vals * 0.975)]

        within_95 = (p025 <= obs_val <= p975)
        status = "NORMAL RANDOM BEHAVIOR" if within_95 else (
            "ABOVE_RANDOM_95_RANGE" if obs_val > p975 else "BELOW_RANDOM_95_RANGE"
        )

        comparisons[k] = {
            "metric_name": k.replace("_", " ").title(),
            "observed": round(obs_val, 2),
            "random_median": round(med, 2),
            "random_95_range": [round(p025, 2), round(p975, 2)],
            "status": status,
            "interpretation": (
                "Normal random behavior (gambler's fallacy to see signal here)"
                if within_95
                else f"Extreme deviation outside 95% random bounds ({status})"
            )
        }

    return {
        "game_key": game_key,
        "game_name": cfg.name,
        "n_draws": n_draws,
        "simulations": simulations,
        "comparisons": comparisons,
        "verdict": (
            "ALL_PATTERNS_CONSISTENT_WITH_RANDOM_VARIATION"
            if all(c["status"] == "NORMAL RANDOM BEHAVIOR" for c in comparisons.values())
            else "SOME_PATTERNS_EXCEED_RANDOM_ENVELOPE"
        )
    }
