from __future__ import annotations
import hashlib
import math
import random
from collections import Counter
from itertools import combinations
from .config import GAMES
from .baseline import theoretical_baseline, empirical_baseline, bootstrap_ci
import uuid

MODEL_VERSION = "balanced-v0.1"

def frequency(draws, maximum, window=None):
    ds = draws[-window:] if window else draws
    c = Counter()
    for d in ds:
        c.update(d["numbers"])
    return {n: c[n] for n in range(1, maximum + 1)}

def gaps(draws, maximum):
    out = {}
    for n in range(1, maximum + 1):
        gap = len(draws)
        for i, d in enumerate(reversed(draws)):
            if n in d["numbers"]:
                gap = i
                break
        out[n] = gap
    return out

def stats_summary(draws, game_key):
    cfg = GAMES[game_key]
    f = frequency(draws, cfg.maximum)
    total_slots = len(draws) * cfg.choose
    expected = total_slots / cfg.maximum if cfg.maximum else 0
    chi2 = sum(((v - expected) ** 2 / expected) for v in f.values()) if expected else 0.0
    df = cfg.maximum - 1
    if df > 0 and chi2 > 0:
        z = ((chi2 / df) ** (1/3) - (1 - 2/(9*df))) / math.sqrt(2/(9*df))
        p_approx = 0.5 * math.erfc(z / math.sqrt(2))
    else:
        p_approx = 1.0
    probs = [(v / total_slots) for v in f.values() if v > 0] if total_slots else []
    entropy = -sum(p * math.log2(p) for p in probs) if probs else 0.0
    max_entropy = math.log2(cfg.maximum)
    return {
        "draws": len(draws), "expected_frequency": expected,
        "chi_square": chi2, "chi_square_df": df, "p_approx": p_approx,
        "entropy": entropy, "max_entropy": max_entropy,
        "entropy_ratio": (entropy / max_entropy) if max_entropy else 0.0,
        "frequency": f, "gaps": gaps(draws, cfg.maximum),
    }

def _zmap(values: dict[int, float]):
    xs = list(values.values())
    if not xs: return {k: 0.0 for k in values}
    mean = sum(xs) / len(xs)
    var = sum((x - mean) ** 2 for x in xs) / max(1, len(xs) - 1)
    sd = math.sqrt(var) or 1.0
    return {k: (v - mean) / sd for k, v in values.items()}

def balanced_ticket(draws, game_key, seed_material=""):
    cfg = GAMES[game_key]
    if len(draws) < 10:
        rng = random.Random(seed_material or "cold-start")
        return sorted(rng.sample(range(1, cfg.maximum + 1), cfg.choose))
    f_all = frequency(draws, cfg.maximum)
    f_recent = frequency(draws, cfg.maximum, window=min(60, len(draws)))
    gp = gaps(draws, cfg.maximum)
    za, zr, zg = _zmap(f_all), _zmap(f_recent), _zmap(gp)
    seed = int(hashlib.sha256((seed_material + str(len(draws))).encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    scored = []
    for n in range(1, cfg.maximum + 1):
        score = 0.20 * za[n] + 0.25 * zr[n] + 0.15 * zg[n] + 0.40 * rng.uniform(-1, 1)
        scored.append((score, n))
    picked = [n for _, n in sorted(scored, reverse=True)[:cfg.choose]]
    return sorted(picked)

def fixed_ticket_control(draws, game_key, seed_material=""):
    cfg = GAMES[game_key]
    return list(range(1, cfg.choose + 1))

def hash_random_control(draws, game_key, seed_material=""):
    cfg = GAMES[game_key]
    seed_str = f"hash_random|{game_key}|{seed_material}|{len(draws)}"
    seed = int(hashlib.sha256(seed_str.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    return sorted(rng.sample(range(1, cfg.maximum + 1), cfg.choose))

class ModelRegistry:
    @staticmethod
    def get_model(model_id):
        if model_id == "balanced":
            return balanced_ticket
        elif model_id == "fixed_control":
            return fixed_ticket_control
        elif model_id == "hash_random_control":
            return hash_random_control
        raise ValueError(f"Unknown model_id: {model_id}")

    @staticmethod
    def list_models():
        return ["balanced", "fixed_control", "hash_random_control"]

def dataset_hash_for_backtest(draws):
    h = hashlib.sha256()
    for d in draws:
        canonical = f"{d['game']}|{d['id']}|{d['date']}|{','.join(map(str,sorted(d['numbers'])))}\n"
        h.update(canonical.encode('utf-8'))
    return h.hexdigest()

def walk_forward_backtest(draws, game_key, model_id, model_version, min_train=100, max_tests=500, sims=1000):
    cfg = GAMES[game_key]
    if len(draws) <= min_train:
        raise ValueError(f"Need more than {min_train} draws; currently {len(draws)}")
    start = max(min_train, len(draws) - max_tests)
    
    predict_fn = ModelRegistry.get_model(model_id)
    run_id = str(uuid.uuid4())
    
    total_matches = 0
    model_matches_list = []
    baseline_matches_list = []
    
    results = []
    hist = Counter()
    
    for idx in range(start, len(draws)):
        train = draws[:idx]
        target = draws[idx]
        d_hash = dataset_hash_for_backtest(train)
        
        # STRICT LEAKAGE PREVENTION: predict_fn only sees `train`
        pred = predict_fn(train, game_key, seed_material=f"{target['date']}|{target['id']}")
        m = len(set(pred) & set(target["numbers"]))
        hist[m] += 1
        total_matches += m
        model_matches_list.append(m)
        
        # Empirical baseline
        eb = empirical_baseline(game_key, target, d_hash, run_id, simulations=sims)
        baseline_matches_list.append(eb["mean_matches"])
        
        results.append({
            "target_draw": target["id"],
            "train_start": train[0]["id"] if train else "",
            "train_end": train[-1]["id"] if train else "",
            "dataset_hash_at_prediction_time": d_hash,
            "prediction": pred,
            "actual_result": target["numbers"],
            "match_count": m
        })
        
    n = len(results)
    mean_hits = total_matches / n
    random_mean = sum(baseline_matches_list) / n
    
    ge2 = sum(v for r, v in hist.items() if r >= 2)
    ge3 = sum(v for r, v in hist.items() if r >= 3)
    rate_ge_2 = ge2 / n
    rate_ge_3 = ge3 / n
    
    delta = mean_hits - random_mean
    ci_lower, ci_upper = bootstrap_ci(model_matches_list, baseline_matches_list, iterations=2000, seed=run_id)
    
    if n < 50:
        status = "INSUFFICIENT SAMPLE"
        verdict = "INSUFFICIENT SAMPLE (Need >= 50 tests)"
    elif ci_lower > 0:
        status = "HISTORICAL EDGE"
        verdict = "BACKTEST EDGE DETECTED IN THIS HISTORICAL SAMPLE\nRequires independent out-of-sample validation."
    else:
        status = "NO EDGE"
        verdict = "NO DETECTED PREDICTIVE EDGE"
        
    summary = {
        "method": model_id,
        "model_version": model_version,
        "sample_size": n,
        "match_histogram": dict(sorted(hist.items())),
        "mean_matches": mean_hits,
        "baseline_mean_matches": random_mean,
        "delta": delta,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
        "rate_ge_2": rate_ge_2,
        "rate_ge_3": rate_ge_3,
        "status": status,
        "verdict": verdict,
        "results": results
    }
    return summary

def coverage_tickets_v2(game_key, count, pool_size=1500, seed="LottoLab", strength="medium"):
    cfg = GAMES[game_key]
    count = max(1, min(int(count), 100))
    rng = random.Random(seed)
    # Generate initial candidates
    candidates = {tuple(sorted(rng.sample(range(1, cfg.maximum+1), cfg.choose))) for _ in range(pool_size)}
    selected = []
    
    def pair_overlap(a, b):
        return len(set(a) & set(b))
        
    def jaccard(a, b):
        intersection = len(set(a) & set(b))
        union = len(set(a) | set(b))
        return intersection / union if union > 0 else 0

    while candidates and len(selected) < count:
        best = None
        best_score = None
        for t in list(candidates):
            if not selected:
                best = t
                break
            
            overlaps = [pair_overlap(t, s) for s in selected]
            max_ov = max(overlaps)
            mean_ov = sum(overlaps) / len(overlaps)
            jaccards = [jaccard(t, s) for s in selected]
            mean_jac = sum(jaccards) / len(jaccards)
            
            # Penalize high overlap and high jaccard
            score = (max_ov * 1000) + (mean_ov * 10) + mean_jac
            if best_score is None or score < best_score:
                best, best_score = t, score
        selected.append(best)
        candidates.remove(best)
    
    # Evaluate metrics
    all_pairs = list(combinations(selected, 2))
    overlaps = [pair_overlap(a,b) for a,b in all_pairs] if all_pairs else [0]
    jaccards = [jaccard(a,b) for a,b in all_pairs] if all_pairs else [0]
    unique_numbers = len(set(n for t in selected for n in t))
    
    return {
        "tickets": [list(t) for t in selected],
        "metrics": {
            "unique_numbers_covered": unique_numbers,
            "max_pairwise_overlap": max(overlaps),
            "mean_pairwise_overlap": sum(overlaps) / len(overlaps),
            "mean_jaccard_similarity": sum(jaccards) / len(jaccards),
            "minimum_jaccard_distance": 1.0 - max(jaccards) if all_pairs else 1.0
        }
    }

# Keep original for backwards compatibility or tests if needed
def coverage_tickets(game_key, count, pool_size=1500, seed="LottoLab"):
    return coverage_tickets_v2(game_key, count, pool_size, seed)["tickets"]
