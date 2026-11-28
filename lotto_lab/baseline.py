import math
import random
import hashlib
from typing import Dict, Any, List
from .config import GAMES

def hypergeom_match_prob(maximum: int, choose: int, r: int) -> float:
    if r < 0 or r > choose or choose - r > maximum - choose:
        return 0.0
    return math.comb(choose, r) * math.comb(maximum - choose, choose - r) / math.comb(maximum, choose)

def theoretical_baseline(game_key: str) -> Dict[str, Any]:
    cfg = GAMES[game_key]
    probs = {r: hypergeom_match_prob(cfg.maximum, cfg.choose, r) for r in range(cfg.choose + 1)}
    mean = cfg.choose * cfg.choose / cfg.maximum if cfg.maximum else 0
    return {
        "probs": probs,
        "mean_matches": mean,
        "p_ge_2": sum(v for r, v in probs.items() if r >= 2),
        "p_ge_3": sum(v for r, v in probs.items() if r >= 3),
        "p_ge_4": sum(v for r, v in probs.items() if r >= 4),
        "p_ge_5": sum(v for r, v in probs.items() if r >= 5),
    }

def empirical_baseline(game_key: str, target_draw: Dict[str, Any], dataset_hash: str, run_id: str, simulations=1000) -> Dict[str, Any]:
    cfg = GAMES[game_key]
    seed_str = f"{dataset_hash}|{target_draw['id']}|{target_draw['date']}|{run_id}|empirical_baseline_v0.2"
    seed_int = int(hashlib.sha256(seed_str.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed_int)
    
    matches_hist = {r: 0 for r in range(cfg.choose + 1)}
    total_matches = 0
    
    target_set = set(target_draw["numbers"])
    
    for _ in range(simulations):
        ticket = set(rng.sample(range(1, cfg.maximum + 1), cfg.choose))
        m = len(ticket & target_set)
        matches_hist[m] += 1
        total_matches += m
        
    return {
        "mean_matches": total_matches / simulations,
        "matches_hist": matches_hist,
        "simulations": simulations
    }

def bootstrap_ci(model_matches: List[int], baseline_matches: List[int], iterations=2000, seed="boot") -> tuple:
    n = len(model_matches)
    if n == 0: return 0.0, 0.0
    rng = random.Random(seed)
    
    deltas = [m - b for m, b in zip(model_matches, baseline_matches)]
    
    boot_means = []
    for _ in range(iterations):
        sample = [rng.choice(deltas) for _ in range(n)]
        boot_means.append(sum(sample) / n)
        
    boot_means.sort()
    lower = boot_means[int(iterations * 0.025)]
    upper = boot_means[int(iterations * 0.975)]
    return lower, upper
