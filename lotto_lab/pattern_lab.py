"""Pattern Falsification Lab for LottoLab.

Tests common lottery folk hypotheses (hot, cold, overdue, streaks, balances)
under strict walk-forward evaluation to determine if any display an empirical edge.
"""
from __future__ import annotations
import math
import random
from collections import Counter
from itertools import combinations
from typing import List, Dict, Any, Callable

from .config import GAMES
from .baseline import theoretical_baseline

def _pick_hot(train: List[Dict[str, Any]], game_key: str, window: int = 50) -> List[int]:
    cfg = GAMES[game_key]
    w = train[-window:] if len(train) >= window else train
    counts = Counter()
    for d in w:
        counts.update(d["numbers"])
    ranked = sorted(range(1, cfg.maximum + 1), key=lambda n: (-counts[n], n))
    return sorted(ranked[:cfg.choose])

def _pick_cold(train: List[Dict[str, Any]], game_key: str, window: int = 50) -> List[int]:
    cfg = GAMES[game_key]
    w = train[-window:] if len(train) >= window else train
    counts = Counter()
    for d in w:
        counts.update(d["numbers"])
    ranked = sorted(range(1, cfg.maximum + 1), key=lambda n: (counts[n], n))
    return sorted(ranked[:cfg.choose])

def _pick_overdue(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    gaps = {}
    for ball in range(1, cfg.maximum + 1):
        gap = len(train)
        for idx, d in enumerate(reversed(train)):
            if ball in d["numbers"]:
                gap = idx
                break
        gaps[ball] = gap
    ranked = sorted(range(1, cfg.maximum + 1), key=lambda n: (-gaps[n], n))
    return sorted(ranked[:cfg.choose])

def _pick_avoid_recent(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    last_nums = set(train[-1]["numbers"]) if train else set()
    pool = [n for n in range(1, cfg.maximum + 1) if n not in last_nums]
    rng = random.Random(len(train))
    if len(pool) >= cfg.choose:
        return sorted(rng.sample(pool, cfg.choose))
    return sorted(rng.sample(range(1, cfg.maximum + 1), cfg.choose))

def _pick_repeat_recent(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    last_nums = list(train[-1]["numbers"]) if train else []
    rng = random.Random(len(train))
    needed = cfg.choose - len(last_nums)
    if needed > 0:
        remain = [n for n in range(1, cfg.maximum + 1) if n not in last_nums]
        extra = rng.sample(remain, needed)
        return sorted(last_nums + extra)
    return sorted(last_nums[:cfg.choose])

def _pick_odd_even_balance(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    rng = random.Random(len(train))
    odds = [n for n in range(1, cfg.maximum + 1) if n % 2 == 1]
    evens = [n for n in range(1, cfg.maximum + 1) if n % 2 == 0]
    n_odd = cfg.choose // 2
    n_even = cfg.choose - n_odd
    return sorted(rng.sample(odds, n_odd) + rng.sample(evens, n_even))

def _pick_low_high_balance(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    rng = random.Random(len(train))
    mid = cfg.maximum // 2
    lows = list(range(1, mid + 1))
    highs = list(range(mid + 1, cfg.maximum + 1))
    n_low = cfg.choose // 2
    n_high = cfg.choose - n_low
    return sorted(rng.sample(lows, n_low) + rng.sample(highs, n_high))

def _pick_pair_recurrence(train: List[Dict[str, Any]], game_key: str) -> List[int]:
    cfg = GAMES[game_key]
    if len(train) < 5:
        return sorted(range(1, cfg.choose + 1))
    # Count pair recurrences with the previous draw
    last_nums = set(train[-1]["numbers"])
    affinity = Counter()
    for d in train[-100:]:
        nums = set(d["numbers"])
        overlap = nums & last_nums
        if overlap:
            for n in nums:
                affinity[n] += len(overlap)
    ranked = sorted(range(1, cfg.maximum + 1), key=lambda n: (-affinity[n], n))
    return sorted(ranked[:cfg.choose])

HYPOTHESES: Dict[str, Dict[str, Any]] = {
    "hot_numbers": {
        "name": "Hot Numbers Strategy",
        "description": "Selects numbers with highest frequency in recent 50 draws.",
        "picker": _pick_hot
    },
    "cold_numbers": {
        "name": "Cold Numbers Strategy",
        "description": "Selects numbers with lowest frequency in recent 50 draws.",
        "picker": _pick_cold
    },
    "overdue_numbers": {
        "name": "Overdue Numbers (Longest Gaps)",
        "description": "Selects numbers with longest absence since last appearance.",
        "picker": _pick_overdue
    },
    "recent_winners_avoid": {
        "name": "Avoid Recent Winners",
        "description": "Strictly excludes balls that appeared in the immediately preceding draw.",
        "picker": _pick_avoid_recent
    },
    "recent_winners_repeat": {
        "name": "Repeat Recent Winners",
        "description": "Repeats as many balls as possible from the immediately preceding draw.",
        "picker": _pick_repeat_recent
    },
    "odd_even_balance": {
        "name": "Odd/Even Balanced Portfolio",
        "description": "Forces a balanced split between odd and even numbers.",
        "picker": _pick_odd_even_balance
    },
    "low_high_balance": {
        "name": "Low/High Balanced Portfolio",
        "description": "Forces a balanced split between low and high numbers.",
        "picker": _pick_low_high_balance
    },
    "pair_recurrence": {
        "name": "Pair Recurrence Following Winners",
        "description": "Picks numbers with highest historical affinity to last draw winners.",
        "picker": _pick_pair_recurrence
    }
}

def falsify_pattern(
    game_key: str,
    draws: List[Dict[str, Any]],
    pattern_id: str,
    min_train: int = 100,
    max_tests: int = 300
) -> Dict[str, Any]:
    """Walk-forward test of a pattern hypothesis against random baseline."""
    if pattern_id not in HYPOTHESES:
        raise ValueError(f"Unknown hypothesis: {pattern_id}")

    info = HYPOTHESES[pattern_id]
    picker_fn = info["picker"]

    total_draws = len(draws)
    if total_draws <= min_train:
        return {
            "hypothesis": info["name"],
            "status": "INSUFFICIENT_SAMPLE",
            "message": f"Requires > {min_train} draws, found {total_draws}"
        }

    start = max(min_train, total_draws - max_tests)
    test_draws = total_draws - start

    theo_base = theoretical_baseline(game_key)
    exp_mean = theo_base["mean_matches"]

    model_hits = []
    deltas = []

    for idx in range(start, total_draws):
        train = draws[:idx]
        target = draws[idx]
        pred = picker_fn(train, game_key)
        actual = target["numbers"]
        hits = len(set(pred).intersection(actual))
        model_hits.append(hits)
        deltas.append(hits - exp_mean)

    n = len(deltas)
    mean_hits = sum(model_hits) / n
    mean_delta = sum(deltas) / n

    # Bootstrap 95% CI
    rng = random.Random(42)
    boot_means = [sum(rng.choices(deltas, k=n)) / n for _ in range(5000)]
    boot_means.sort()
    ci_low = boot_means[int(5000 * 0.025)]
    ci_high = boot_means[int(5000 * 0.975)]

    if n < 50:
        verdict = "INSUFFICIENT_SAMPLE"
    elif ci_low > 0:
        verdict = "HISTORICAL_EDGE_CANDIDATE"
    elif ci_high < 0:
        verdict = "UNDERPERFORMS_RANDOM"
    else:
        verdict = "NO_DETECTED_EDGE"

    return {
        "hypothesis_id": pattern_id,
        "hypothesis_name": info["name"],
        "description": info["description"],
        "test_draws": n,
        "model_mean": round(mean_hits, 4),
        "random_mean": round(exp_mean, 4),
        "delta": round(mean_delta, 4),
        "ci_95": [round(ci_low, 4), round(ci_high, 4)],
        "verdict": verdict,
        "interpretation": (
            f"{info['name']} shows {verdict}: "
            f"Mean hits {mean_hits:.4f} vs random expectation {exp_mean:.4f} (Delta {mean_delta:+.4f}, CI [{ci_low:+.4f}, {ci_high:+.4f}])."
        )
    }
