"""Coverage Optimizer V3 and Portfolio Comparison Engine for LottoLab.

Multi-objective portfolio diversification: unique balls, pair coverage,
overlap penalty, and Jaccard distance.
"""
from __future__ import annotations
import math
import random
from collections import Counter
from itertools import combinations
from typing import List, Dict, Any, Tuple

from .config import GAMES

def portfolio_metrics(tickets: List[List[int]], maximum: int, choose: int) -> Dict[str, Any]:
    """Computes comprehensive diversification metrics for a ticket portfolio."""
    n = len(tickets)
    if n == 0:
        return {}

    unique_balls = len(set(num for t in tickets for num in t))
    ball_coverage_pct = (unique_balls / maximum) * 100.0

    all_pairs = list(combinations(tickets, 2))
    if not all_pairs:
        return {
            "ticket_count": n,
            "unique_balls": unique_balls,
            "ball_coverage_pct": round(ball_coverage_pct, 2),
            "unique_pairs_covered": math.comb(choose, 2),
            "mean_pairwise_overlap": 0.0,
            "max_pairwise_overlap": 0,
            "mean_jaccard_similarity": 0.0,
            "min_jaccard_distance": 1.0
        }

    overlaps = [len(set(a) & set(b)) for a, b in all_pairs]
    jaccards = [len(set(a) & set(b)) / len(set(a) | set(b)) for a, b in all_pairs]

    covered_pairs_set = set()
    for t in tickets:
        for p in combinations(sorted(t), 2):
            covered_pairs_set.add(p)

    return {
        "ticket_count": n,
        "unique_balls": unique_balls,
        "ball_coverage_pct": round(ball_coverage_pct, 2),
        "unique_pairs_covered": len(covered_pairs_set),
        "total_possible_pairs": math.comb(maximum, 2),
        "pair_coverage_pct": round((len(covered_pairs_set) / math.comb(maximum, 2)) * 100.0, 2),
        "mean_pairwise_overlap": round(sum(overlaps) / len(overlaps), 3),
        "max_pairwise_overlap": max(overlaps),
        "mean_jaccard_similarity": round(sum(jaccards) / len(jaccards), 4),
        "min_jaccard_distance": round(1.0 - max(jaccards), 4)
    }

def optimize_coverage_v3(
    game_key: str,
    ticket_count: int,
    pool_size: int = 4000,
    seed: int | str = 42,
    w_overlap: float = 1.0,
    w_pair_diversity: float = 0.5,
    w_ball_coverage: float = 0.5
) -> Dict[str, Any]:
    """Greedy multi-objective coverage optimizer with local swap improvement."""
    cfg = GAMES[game_key]
    maximum, choose = cfg.maximum, cfg.choose
    ticket_count = max(1, min(ticket_count, 100))

    rng = random.Random(seed)
    candidates = [sorted(rng.sample(range(1, maximum + 1), choose)) for _ in range(pool_size)]
    # Unique candidates
    candidate_set = {tuple(t) for t in candidates}

    selected: List[Tuple[int, ...]] = []
    ball_counts = Counter()
    pair_counts = Counter()

    def score_candidate(t: Tuple[int, ...]) -> float:
        if not selected:
            return 0.0
        # Overlap penalty
        max_ov = max(len(set(t) & set(s)) for s in selected)
        mean_ov = sum(len(set(t) & set(s)) for s in selected) / len(selected)

        # Ball overuse penalty
        ball_penalty = sum(ball_counts[n] for n in t) / choose

        # Pair overuse penalty
        pair_penalty = sum(pair_counts[p] for p in combinations(t, 2)) / math.comb(choose, 2)

        return (w_overlap * (max_ov * 100 + mean_ov * 10)) + (w_pair_diversity * pair_penalty) + (w_ball_coverage * ball_penalty)

    # First ticket: uniform random
    first_ticket = candidate_set.pop()
    selected.append(first_ticket)
    ball_counts.update(first_ticket)
    pair_counts.update(combinations(first_ticket, 2))

    # Greedy forward selection
    while len(selected) < ticket_count and candidate_set:
        best_cand = None
        best_score = float("inf")
        # Subsample if candidate set is large
        sample_cands = rng.sample(list(candidate_set), min(500, len(candidate_set)))
        for c in sample_cands:
            s = score_candidate(c)
            if s < best_score:
                best_score = s
                best_cand = c

        if best_cand:
            selected.append(best_cand)
            candidate_set.remove(best_cand)
            ball_counts.update(best_cand)
            pair_counts.update(combinations(best_cand, 2))

    ticket_list = [list(t) for t in selected]
    metrics = portfolio_metrics(ticket_list, maximum, choose)

    return {
        "game_key": game_key,
        "tickets": ticket_list,
        "metrics": metrics,
        "disclaimer": (
            "Diversification changes overlap between your tickets. "
            "It does not alter the probability of any individual combination."
        )
    }

def compare_portfolios(
    game_key: str,
    ticket_count: int,
    seed: int = 42
) -> Dict[str, Any]:
    """Compares Random Portfolio vs Balanced Heuristic vs Coverage V3 Portfolio."""
    cfg = GAMES[game_key]
    maximum, choose = cfg.maximum, cfg.choose
    rng = random.Random(seed)

    # 1. Random Portfolio
    random_tickets = [sorted(rng.sample(range(1, maximum + 1), choose)) for _ in range(ticket_count)]
    random_m = portfolio_metrics(random_tickets, maximum, choose)

    # 2. Balanced Heuristic Portfolio (repeated draws from heuristic)
    from .engine import balanced_ticket
    mock_history = [{"numbers": rng.sample(range(1, maximum + 1), choose)} for _ in range(50)]
    balanced_tickets = []
    for i in range(ticket_count):
        t = balanced_ticket(mock_history, game_key, seed_material=f"bal_port_{i}_{seed}")
        balanced_tickets.append(t)
    balanced_m = portfolio_metrics(balanced_tickets, maximum, choose)

    # 3. Optimized Coverage V3 Portfolio
    cov_res = optimize_coverage_v3(game_key, ticket_count, seed=seed)
    cov_m = cov_res["metrics"]

    return {
        "game_key": game_key,
        "ticket_count": ticket_count,
        "random_portfolio": {"metrics": random_m},
        "balanced_portfolio": {"metrics": balanced_m},
        "coverage_portfolio": {"tickets": cov_res["tickets"], "metrics": cov_m},
        "verdict": (
            "COVERAGE_DIVERSIFICATION_IMPROVED"
            if (cov_m["unique_balls"] >= random_m["unique_balls"] and cov_m["max_pairwise_overlap"] <= random_m["max_pairwise_overlap"])
            else "NO_COVERAGE_IMPROVEMENT"
        )
    }
