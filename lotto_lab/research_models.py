"""Research Model Families for LottoLab Phase 3 Tournament.

Strictly limited to 5 explainable statistical models with explicit failure modes,
complexity accounting, and parameter specifications. No AI marketing claims.
"""
from __future__ import annotations
import math
import random
from collections import Counter
from itertools import combinations
from typing import List, Dict, Any, Tuple

from .config import GAMES

def predict_frequency_shrinkage_v1(
    train: List[Dict[str, Any]], game_key: str, params: Dict[str, Any] = None
) -> List[int]:
    """1. Empirical Bayes / James-Stein frequency shrinkage toward uniform distribution."""
    cfg = GAMES[game_key]
    params = params or {}
    shrinkage_factor = float(params.get("shrinkage_factor", 0.5))  # lambda in [0, 1]
    
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(train)
    if n_draws < 10:
        return sorted(range(1, choose + 1))
        
    counts = Counter()
    for d in train:
        counts.update(d["numbers"])
        
    total_slots = n_draws * choose
    uniform_prob = 1.0 / maximum
    
    # Shrunk probability = (1 - lambda) * empirical + lambda * uniform
    scored = []
    for n in range(1, maximum + 1):
        emp_prob = counts[n] / total_slots
        shrunk_score = (1.0 - shrinkage_factor) * emp_prob + shrinkage_factor * uniform_prob
        # Deterministic small tie-breaker
        scored.append((shrunk_score, -n))
        
    ranked = sorted(scored, reverse=True)
    return sorted([-item[1] for item in ranked[:choose]])

def predict_recency_weighted_v1(
    train: List[Dict[str, Any]], game_key: str, params: Dict[str, Any] = None
) -> List[int]:
    """2. Exponential decay recency weighting."""
    cfg = GAMES[game_key]
    params = params or {}
    half_life = float(params.get("half_life", 30.0))  # decay half-life in draws
    decay_rate = math.log(2.0) / max(1.0, half_life)
    
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(train)
    if n_draws < 5:
        return sorted(range(1, choose + 1))
        
    weights = [0.0] * (maximum + 1)
    for idx, d in enumerate(train):
        age = n_draws - 1 - idx
        w = math.exp(-decay_rate * age)
        for num in d["numbers"]:
            weights[num] += w
            
    scored = [(weights[n], -n) for n in range(1, maximum + 1)]
    ranked = sorted(scored, reverse=True)
    return sorted([-item[1] for item in ranked[:choose]])

def predict_gap_hazard_v1(
    train: List[Dict[str, Any]], game_key: str, params: Dict[str, Any] = None
) -> List[int]:
    """3. Gap hazard model (Weibull-shaped hazard on draw intervals)."""
    cfg = GAMES[game_key]
    params = params or {}
    shape = float(params.get("shape", 1.0))  # shape > 1 indicates increasing hazard (gambler's belief), < 1 clustering
    
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(train)
    if n_draws < 5:
        return sorted(range(1, choose + 1))
        
    # Calculate current gap for each ball
    gaps = {}
    for ball in range(1, maximum + 1):
        gap = n_draws
        for idx, d in enumerate(reversed(train)):
            if ball in d["numbers"]:
                gap = idx
                break
        gaps[ball] = gap
        
    p_ball = choose / maximum
    scale = (maximum / choose) if p_ball > 0 else 10.0
    
    scored = []
    for ball in range(1, maximum + 1):
        g = gaps[ball]
        # Weibull hazard function h(t) = (k/lambda) * (t/lambda)^(k-1)
        hazard = (shape / scale) * ((max(0.1, g) / scale) ** (shape - 1.0))
        scored.append((hazard, -ball))
        
    ranked = sorted(scored, reverse=True)
    return sorted([-item[1] for item in ranked[:choose]])

def predict_pair_regularized_v1(
    train: List[Dict[str, Any]], game_key: str, params: Dict[str, Any] = None
) -> List[int]:
    """4. Pair co-occurrence with L2 regularization penalty against noisy co-occurrences."""
    cfg = GAMES[game_key]
    params = params or {}
    l2_reg = float(params.get("l2_penalty", 5.0))
    
    maximum, choose = cfg.maximum, cfg.choose
    n_draws = len(train)
    if n_draws < 10:
        return sorted(range(1, choose + 1))
        
    # Build pair correlation matrix
    pair_counts = Counter()
    single_counts = Counter()
    for d in train:
        nums = sorted(d["numbers"])
        single_counts.update(nums)
        for p in combinations(nums, 2):
            pair_counts[p] += 1
            
    # Score numbers based on regularized mutual affinity with recent draws
    recent_draws = train[-5:]
    recent_balls = set(n for d in recent_draws for n in d["numbers"])
    
    scored = []
    for n in range(1, maximum + 1):
        affinity_score = 0.0
        for r in recent_balls:
            if n == r:
                continue
            pair = (min(n, r), max(n, r))
            obs_cnt = pair_counts.get(pair, 0)
            # Regularized score: observed / (expected + l2)
            reg_score = obs_cnt / (1.0 + l2_reg)
            affinity_score += reg_score
        scored.append((affinity_score, -n))
        
    ranked = sorted(scored, reverse=True)
    return sorted([-item[1] for item in ranked[:choose]])

def predict_hybrid_regularized_v1(
    train: List[Dict[str, Any]], game_key: str, params: Dict[str, Any] = None
) -> List[int]:
    """5. Regularized linear combination of frequency shrinkage, recency, and gap hazard."""
    cfg = GAMES[game_key]
    params = params or {}
    w_freq = float(params.get("w_freq", 0.4))
    w_recency = float(params.get("w_recency", 0.3))
    w_gap = float(params.get("w_gap", 0.3))
    
    maximum, choose = cfg.maximum, cfg.choose
    if len(train) < 10:
        return sorted(range(1, choose + 1))
        
    # Get scores from sub-models
    p1 = predict_frequency_shrinkage_v1(train, game_key, params)
    p2 = predict_recency_weighted_v1(train, game_key, params)
    p3 = predict_gap_hazard_v1(train, game_key, params)
    
    # Borda count rank aggregation
    borda_scores = Counter()
    for rank, num in enumerate(reversed(p1)):
        borda_scores[num] += (rank + 1) * w_freq
    for rank, num in enumerate(reversed(p2)):
        borda_scores[num] += (rank + 1) * w_recency
    for rank, num in enumerate(reversed(p3)):
        borda_scores[num] += (rank + 1) * w_gap
        
    ranked = sorted(borda_scores.items(), key=lambda x: (-x[1], x[0]))
    return sorted([item[0] for item in ranked[:choose]])

RESEARCH_MODELS: Dict[str, Dict[str, Any]] = {
    "frequency_shrinkage_v1": {
        "model_id": "frequency_shrinkage_v1",
        "name": "Frequency Shrinkage (James-Stein)",
        "version": "1.0",
        "status": "RESEARCH",
        "predict_fn": predict_frequency_shrinkage_v1,
        "parameters": {"shrinkage_factor": 0.5},
        "parameter_grid": {"shrinkage_factor": [0.1, 0.3, 0.5, 0.7, 0.9]},
        "parameter_count": 1,
        "feature_count": 1,
        "model_complexity": "Low (Linear Bayesian Shrinkage)",
        "theory": "Shrinks sample noisy frequencies toward uniform prior to reduce variance.",
        "failure_modes": "Fails if true lottery draws are strictly IID uniform (shrinkage just converges to noise)."
    },
    "recency_weighted_v1": {
        "model_id": "recency_weighted_v1",
        "name": "Exponential Recency Weighting",
        "version": "1.0",
        "status": "RESEARCH",
        "predict_fn": predict_recency_weighted_v1,
        "parameters": {"half_life": 30.0},
        "parameter_grid": {"half_life": [15.0, 30.0, 60.0, 100.0]},
        "parameter_count": 1,
        "feature_count": 1,
        "model_complexity": "Low (Exponential Decay)",
        "theory": "Weights recent draws exponentially more heavily under non-stationary assumption.",
        "failure_modes": "Overfits transient sample clustering in stationary random processes."
    },
    "gap_hazard_v1": {
        "model_id": "gap_hazard_v1",
        "name": "Weibull Gap Hazard",
        "version": "1.0",
        "status": "RESEARCH",
        "predict_fn": predict_gap_hazard_v1,
        "parameters": {"shape": 1.1},
        "parameter_grid": {"shape": [0.8, 1.0, 1.2, 1.5]},
        "parameter_count": 1,
        "feature_count": 1,
        "model_complexity": "Low (Parametric Hazard)",
        "theory": "Models recurrence hazard as a function of elapsed gap length.",
        "failure_modes": "In memoryless Poisson processes, hazard is strictly constant; any shape != 1 is gambler's fallacy."
    },
    "pair_regularized_v1": {
        "model_id": "pair_regularized_v1",
        "name": "L2 Regularized Pair Co-occurrence",
        "version": "1.0",
        "status": "RESEARCH",
        "predict_fn": predict_pair_regularized_v1,
        "parameters": {"l2_penalty": 5.0},
        "parameter_grid": {"l2_penalty": [1.0, 5.0, 10.0, 20.0]},
        "parameter_count": 1,
        "feature_count": 2,
        "model_complexity": "Medium (Bivariate Matrix with L2 Penalty)",
        "theory": "Captures 2nd-order ball interactions while penalizing sparse co-occurrence noise.",
        "failure_modes": "Combinatorial pairs have huge sample variance; prone to spurious historical correlations."
    },
    "hybrid_regularized_v1": {
        "model_id": "hybrid_regularized_v1",
        "name": "Hybrid Regularized Linear Ensemble",
        "version": "1.0",
        "status": "RESEARCH",
        "predict_fn": predict_hybrid_regularized_v1,
        "parameters": {"w_freq": 0.4, "w_recency": 0.3, "w_gap": 0.3},
        "parameter_grid": {"w_freq": [0.3, 0.5], "w_recency": [0.2, 0.4], "w_gap": [0.2, 0.4]},
        "parameter_count": 3,
        "feature_count": 3,
        "model_complexity": "Medium-High (Borda Ensemble)",
        "theory": "Ensemble of shrinkage, recency, and gap hazard to balance individual failure modes.",
        "failure_modes": "Multi-parameter risk of overfitting sample noise in historical tuning."
    }
}
