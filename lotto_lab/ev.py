"""Exact Combinatorics and Expected Value (EV) Engine for LottoLab.

Separates Mathematical Odds from Gross Payout and Net Expected Value.
Integrates versioned TaxPolicy and verified GameRule specifications.
Models statutory ticket-level tax semantics (per ticket per draw).
Supports verified games (Mega 6/45, Power 6/55, Lotto 5/35).
Supports draw modes (NORMAL_DRAW vs JACKPOT_SHARE_DRAW guard).
"""
from __future__ import annotations
import math
from fractions import Fraction
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from .config import GAMES
from .tax_policy import get_tax_policy, calculate_ticket_lottery_tax, TaxPolicy
from .game_rules import get_game_rule, GameRule, get_lotto_535_outcome_space

def exact_combinatorics(game_key: str) -> Dict[str, Any]:
    """Calculates pure mathematical odds using exact combinatorics."""
    rule = get_game_rule(game_key)
    pool = rule.main_pool_size
    pick = rule.main_pick_count
    total_combinations = rule.total_combinations

    # Main pool hypergeometric probabilities
    # (Sum over k in 0..pick equals 1.0)
    main_total = math.comb(pool, pick)
    tier_probs = {}
    cum_probs = {}

    for k in range(pick + 1):
        if pick - k > pool - pick:
            count_k = 0
        else:
            count_k = math.comb(pick, k) * math.comb(pool - pick, pick - k)
        prob_k = count_k / main_total
        tier_probs[k] = {
            "matches": k,
            "favorable_combinations": count_k,
            "probability": prob_k,
            "odds_one_in": round(1.0 / prob_k, 2) if prob_k > 0 else float("inf")
        }

    running_cum = 0.0
    for k in reversed(range(pick + 1)):
        running_cum += tier_probs[k]["probability"]
        cum_probs[k] = {
            "at_least_matches": k,
            "probability": running_cum,
            "odds_one_in": round(1.0 / running_cum, 2) if running_cum > 0 else float("inf")
        }

    res: Dict[str, Any] = {
        "game_key": game_key,
        "game_name": rule.display_name,
        "pool_size": pool,
        "pick_count": pick,
        "choose": pick,
        "total_combinations": total_combinations,
        "exact_probabilities": tier_probs,
        "cumulative_probabilities": cum_probs,
        "concept": "MATHEMATICAL_ODDS"
    }

    # If game has special ball rules, provide explicit bivariate outcome representation
    if game_key == "power_535":
        bivariate = get_lotto_535_outcome_space()
        res["bivariate_outcomes"] = bivariate
        res["bivariate_probability_sum"] = sum(o["probability"] for o in bivariate)
        res["special_pool_size"] = rule.special_ball_rules.get("special_pool_size", 12)

    return res

def calculate_expected_value(
    game_key: str,
    advertised_jackpot: Optional[float] = None,
    advertised_jackpot_2: Optional[float] = None,
    expected_split_winners: float = 1.0,
    draw_mode: str = "NORMAL_DRAW",
    ticket_type: str = "SINGLE",
    payout_date: Optional[str] = None,
    tax_policy_id: Optional[str] = None
) -> Dict[str, Any]:
    """Calculates Gross Expected Payout and Net Expected Value per ticket.
    
    Strictly separates:
    1. Mathematical Odds (Combinatorics)
    2. Gross Expected Payout (Probability x Gross Prize)
    3. Net Expected Value (Gross EV - Tax - Ticket Price, with winner-split scenarios).
    
    Draw Modes:
    - NORMAL_DRAW: Standard verified prize schedules.
    - JACKPOT_SHARE_DRAW: Special rollover draw when Jackpot exceeds 12B without a winner.
      Guarded: Returns SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED until official
      redistribution formula across tiers is verified from regulatory filings.
      
    Ticket Types:
    - SINGLE: Simple one-combination ticket. Mutually exclusive prize outcomes.
    - BAO / MULTI: Guarded: Returns MULTI_COMBINATION_TAX_EV_NOT_SUPPORTED unless
      all component payouts on the same physical ticket are modeled together.
    """
    rule = get_game_rule(game_key)
    if rule.ev_status != "VERIFIED":
        return {
            "game_key": game_key,
            "game_name": rule.display_name,
            "ev_status": "RULES_NOT_VERIFIED_FOR_EV",
            "net_ev_status": "UNAVAILABLE",
            "message": f"Exact official prize rules not verified for {rule.display_name}; EV unavailable.",
            "rule_version": rule.rule_version,
            "official_source": rule.official_source
        }

    # Guard 1: Multi-combination / Bao tickets
    if ticket_type != "SINGLE":
        return {
            "game_key": game_key,
            "game_name": rule.display_name,
            "ev_status": "MULTI_COMBINATION_TAX_EV_NOT_SUPPORTED",
            "net_ev_status": "UNAVAILABLE",
            "message": (
                "Multi-combination and Bao tickets cannot be accurately modeled under statutory "
                "ticket-level tax rules without grouping all simultaneous winning combinations on "
                "the same physical ticket. Calculation disabled to prevent incorrect tax modeling."
            ),
            "ticket_type": ticket_type
        }

    # Guard 2: Jackpot Share-Draw Mode
    if draw_mode == "JACKPOT_SHARE_DRAW":
        return {
            "game_key": game_key,
            "game_name": rule.display_name,
            "draw_mode": "JACKPOT_SHARE_DRAW",
            "ev_status": "SHARE_DRAW_EV_UNAVAILABLE_RULE_NOT_VERIFIED",
            "net_ev_status": "UNAVAILABLE",
            "message": (
                "The exact official mathematical redistribution algorithm for 'Chia Giải Độc Đắc' "
                "(when Jackpot > 12B without a winner) is not specified in the standard prize table. "
                "EV calculation is disabled for share-draw mode until participation rules confirm "
                "the exact tier allocation formula."
            ),
            "rule_version": rule.rule_version,
            "official_source": rule.official_source
        }

    tax_policy = get_tax_policy(payout_date=payout_date, policy_id=tax_policy_id)
    ticket_price = rule.ticket_price

    gross_ev = 0.0
    net_ev = 0.0
    tier_details = []

    for tier in rule.prize_tiers:
        prob = tier.probability

        if tier.tier_type == "variable":
            if tier.tier_id == "jackpot_2":
                nom = advertised_jackpot_2 if advertised_jackpot_2 is not None else tier.min_or_fixed_amount
            else:
                nom = advertised_jackpot if advertised_jackpot is not None else tier.min_or_fixed_amount
            # Split-winner scenario applies to variable jackpots
            effective_gross = nom / max(1.0, expected_split_winners)
        else:
            effective_gross = tier.min_or_fixed_amount

        # Calculate statutory ticket-level tax for a single-combination ticket winning this tier
        tax_res = calculate_ticket_lottery_tax(
            prize_components=[effective_gross],
            ticket_id_or_context=f"ticket_{tier.tier_id}",
            draw_id_or_context="normal_draw",
            policy=tax_policy
        )
        effective_net = tax_res["net"]

        tier_gross_ev = prob * effective_gross
        tier_net_ev = prob * effective_net

        gross_ev += tier_gross_ev
        net_ev += tier_net_ev

        tier_details.append({
            "tier_id": tier.tier_id,
            "tier_name": tier.name,
            "probability": prob,
            "ways_to_win": tier.ways_to_win,
            "nominal_prize": effective_gross,
            "tax": tax_res["tax"],
            "after_tax_prize": effective_net,
            "gross_ev_component": round(tier_gross_ev, 4),
            "net_ev_component": round(tier_net_ev, 4)
        })

    net_profit_ev = net_ev - ticket_price
    rtp_gross = (gross_ev / ticket_price) * 100.0
    rtp_net = (net_ev / ticket_price) * 100.0

    return {
        "game_key": game_key,
        "game_name": rule.display_name,
        "draw_mode": draw_mode,
        "ev_status": "VERIFIED",
        "net_ev_status": "CALCULATED",
        "game_rule_version": rule.rule_version,
        "tax_policy_id": tax_policy.policy_id,
        "tax_policy_basis": tax_policy.basis,
        "tax_source_name": tax_policy.source_name,
        "tax_threshold_vnd": tax_policy.threshold_vnd,
        "tax_rate": tax_policy.tax_rate,
        "ticket_price": ticket_price,
        "advertised_jackpot": advertised_jackpot or rule.prize_tiers[0].min_or_fixed_amount,
        "expected_split_winners": expected_split_winners,
        "scenario_type": f"SCENARIO ESTIMATE ({expected_split_winners:.1f} winners assumed, {draw_mode})",
        "calculation_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "payout_date": payout_date or "CURRENT",
        "gross_expected_payout": round(gross_ev, 2),
        "net_expected_payout_after_tax": round(net_ev, 2),
        "net_profit_ev": round(net_profit_ev, 2),
        "return_to_player_gross_pct": round(rtp_gross, 2),
        "return_to_player_net_pct": round(rtp_net, 2),
        "policy_verified_at": tax_policy.verified_at,
        "tier_details": tier_details,
        "disclaimer": (
            "Current configured Vietnam lottery tax policy applies a 10% tax rate to taxable "
            "lottery winnings above 20,000,000 VND per lottery ticket in one drawing, subject to "
            "the configured policy effective date. This is an informational calculation, not tax/legal advice. "
            "Net EV is strongly reduced by jackpot sharing, taxes, and high variance. Lottery is not a profitable investment."
        )
    }
