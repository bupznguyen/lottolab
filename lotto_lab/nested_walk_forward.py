"""Nested Walk-Forward Research Engine.

Strict nested cross-validation: for each target draw T, parameter selection
is performed strictly inside the inner training window (draws < T).
Zero future leakage.
"""
from __future__ import annotations
import math
import random
from typing import List, Dict, Any, Tuple

from .config import GAMES
from .baseline import theoretical_baseline
from .research_models import RESEARCH_MODELS

def nested_walk_forward_eval(
    game_key: str,
    draws: List[Dict[str, Any]],
    model_id: str,
    min_train: int = 150,
    max_tests: int = 200,
    inner_val_size: int = 40
) -> Dict[str, Any]:
    """Runs a nested walk-forward evaluation for a research model family.
    
    Outer loop: iterates over target draws T.
    Inner loop: evaluates parameter grid on inner window < T to choose theta*, then predicts T.
    """
    if model_id not in RESEARCH_MODELS:
        raise ValueError(f"Unknown research model: {model_id}")

    m_info = RESEARCH_MODELS[model_id]
    predict_fn = m_info["predict_fn"]
    param_grid = m_info["parameter_grid"]

    total_draws = len(draws)
    if total_draws <= min_train:
        return {
            "model_id": model_id,
            "status": "INSUFFICIENT_SAMPLE",
            "message": f"Requires > {min_train} draws, found {total_draws}"
        }

    start = max(min_train, total_draws - max_tests)
    theo_base = theoretical_baseline(game_key)
    exp_mean = theo_base["mean_matches"]

    # Flatten parameter grid
    grid_keys = list(param_grid.keys())
    from itertools import product
    all_combos = list(product(*(param_grid[k] for k in grid_keys)))
    param_configs = [dict(zip(grid_keys, c)) for c in all_combos]

    model_hits = []
    deltas = []
    selected_params_history = []

    for idx in range(start, total_draws):
        train = draws[:idx]
        target = draws[idx]

        # Inner loop: Parameter optimization strictly on draws[:idx]
        best_param = param_configs[0]
        if len(param_configs) > 1 and len(train) >= inner_val_size + 30:
            inner_train_end = len(train) - inner_val_size
            inner_val_draws = train[inner_train_end:]

            best_inner_score = -999.0
            for p in param_configs:
                # Score candidate p on inner validation fold
                inner_hits = 0
                for v_idx, v_target in enumerate(inner_val_draws):
                    sub_train = train[: inner_train_end + v_idx]
                    v_pred = predict_fn(sub_train, game_key, p)
                    inner_hits += len(set(v_pred).intersection(v_target["numbers"]))
                avg_inner_hits = inner_hits / len(inner_val_draws)
                if avg_inner_hits > best_inner_score:
                    best_inner_score = avg_inner_hits
                    best_param = p

        selected_params_history.append(best_param)

        # Freeze chosen parameter and predict target T
        pred = predict_fn(train, game_key, best_param)
        hits = len(set(pred).intersection(target["numbers"]))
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

    rate_2plus = sum(1 for h in model_hits if h >= 2) / n
    rate_3plus = sum(1 for h in model_hits if h >= 3) / n

    if n < 50:
        verdict = "INSUFFICIENT_SAMPLE"
    elif ci_low > 0:
        verdict = "HISTORICAL_EDGE_CANDIDATE"
    elif ci_high < 0:
        verdict = "UNDERPERFORMS_RANDOM"
    else:
        verdict = "NO_DETECTED_EDGE"

    return {
        "model_id": model_id,
        "model_name": m_info["name"],
        "version": m_info["version"],
        "parameter_count": m_info["parameter_count"],
        "feature_count": m_info["feature_count"],
        "complexity": m_info["model_complexity"],
        "test_draws": n,
        "model_mean": round(mean_hits, 4),
        "random_mean": round(exp_mean, 4),
        "delta": round(mean_delta, 4),
        "ci_95": [round(ci_low, 4), round(ci_high, 4)],
        "rate_2plus": round(rate_2plus, 4),
        "rate_3plus": round(rate_3plus, 4),
        "rate_2plus_theo": round(theo_base["p_ge_2"], 4),
        "rate_3plus_theo": round(theo_base["p_ge_3"], 4),
        "verdict": verdict,
        "sample_selected_params": selected_params_history[-1] if selected_params_history else {}
    }
