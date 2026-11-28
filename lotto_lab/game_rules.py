"""Game Rules Engine for LottoLab.

Defines independent, auditable game rule specifications, combinatorics,
and official prize tier schedules for each lottery product.
Supported games:
- Mega 6/45 (power_645)
- Power 6/55 (power_655)
- Lotto 5/35 (power_535)
"""
from __future__ import annotations
import math
from fractions import Fraction
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple

@dataclass(frozen=True)
class PrizeTierRule:
    tier_id: str
    name: str
    tier_type: str            # 'variable' (jackpot) or 'fixed'
    min_or_fixed_amount: float
    ways_to_win: int           # Exact favorable combinations
    probability: float         # ways_to_win / total_combinations
    matches_main: int
    matches_special: int       # 1 if special required, 0 if special forbidden/not-applicable, -1 if any
    taxable: bool              # True if typical prize exceeds tax threshold

@dataclass(frozen=True)
class GameRule:
    game_id: str
    display_name: str
    main_pool_size: int
    main_pick_count: int
    special_ball_rules: Dict[str, Any]
    ticket_price: float
    total_combinations: int
    prize_tiers: List[PrizeTierRule]
    effective_from: Optional[str]
    effective_to: Optional[str]
    rule_version: str
    official_source: str
    verified_at: str
    ev_status: str             # 'VERIFIED' or 'RULES_NOT_VERIFIED_FOR_EV'

    @property
    def game_key(self) -> str:
        return self.game_id

def _build_mega_645_rules() -> GameRule:
    pool, pick = 45, 6
    total_comb = math.comb(pool, pick)  # 8,145,060

    # Combinations for Mega 6/45:
    # Jackpot: C(6,6)*C(39,0) = 1
    # Nhat:    C(6,5)*C(39,1) = 6 * 39 = 234
    # Nhi:     C(6,4)*C(39,2) = 15 * 741 = 11,115
    # Ba:      C(6,3)*C(39,3) = 20 * 9,139 = 182,780
    ways_jackpot = 1
    ways_nhat = math.comb(6, 5) * math.comb(39, 1)
    ways_nhi = math.comb(6, 4) * math.comb(39, 2)
    ways_ba = math.comb(6, 3) * math.comb(39, 3)

    tiers = [
        PrizeTierRule(
            tier_id="jackpot", name="Jackpot", tier_type="variable",
            min_or_fixed_amount=12_000_000_000.0, ways_to_win=ways_jackpot,
            probability=ways_jackpot / total_comb, matches_main=6, matches_special=0, taxable=True
        ),
        PrizeTierRule(
            tier_id="giai_nhat", name="Giải Nhất", tier_type="fixed",
            min_or_fixed_amount=10_000_000.0, ways_to_win=ways_nhat,
            probability=ways_nhat / total_comb, matches_main=5, matches_special=0, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_nhi", name="Giải Nhì", tier_type="fixed",
            min_or_fixed_amount=300_000.0, ways_to_win=ways_nhi,
            probability=ways_nhi / total_comb, matches_main=4, matches_special=0, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_ba", name="Giải Ba", tier_type="fixed",
            min_or_fixed_amount=30_000.0, ways_to_win=ways_ba,
            probability=ways_ba / total_comb, matches_main=3, matches_special=0, taxable=False
        ),
    ]

    return GameRule(
        game_id="power_645",
        display_name="Mega 6/45",
        main_pool_size=pool,
        main_pick_count=pick,
        special_ball_rules={"has_special": False},
        ticket_price=10_000.0,
        total_combinations=total_comb,
        prize_tiers=tiers,
        effective_from="2016-07-18",
        effective_to=None,
        rule_version="mega_645_v1",
        official_source="https://vietlott.vn/vi/choi/mega-6-45/cach-choi",
        verified_at="2026-07-01",
        ev_status="VERIFIED"
    )

def _build_power_655_rules() -> GameRule:
    pool, pick = 55, 6
    total_comb = math.comb(pool, pick)  # 28,989,675

    # Power 6/55 has 6 main balls + 1 special bonus ball drawn from remaining 49 balls.
    # Jackpot 1: matches all 6 main balls. Ways = 1.
    # Jackpot 2: matches 5 of 6 main balls AND matches the special ball.
    #            Ways = C(6,5) * C(1,1) = 6 * 1 = 6.
    # Giai Nhat: matches 5 of 6 main balls, but NOT the special ball.
    #            Ways = C(6,5) * C(48,1) = 6 * 48 = 288.
    #            (Note: 6 + 288 = 294 = C(6,5)*C(49,1), exact partition of 5-match sets).
    # Giai Nhi:  matches 4 of 6 main balls.
    #            Ways = C(6,4) * C(49,2) = 15 * 1,176 = 17,640.
    # Giai Ba:   matches 3 of 6 main balls.
    #            Ways = C(6,3) * C(49,3) = 20 * 18,424 = 368,480.
    ways_jp1 = 1
    ways_jp2 = math.comb(6, 5) * 1
    ways_nhat = math.comb(6, 5) * 48
    ways_nhi = math.comb(6, 4) * math.comb(49, 2)
    ways_ba = math.comb(6, 3) * math.comb(49, 3)

    tiers = [
        PrizeTierRule(
            tier_id="jackpot_1", name="Jackpot 1", tier_type="variable",
            min_or_fixed_amount=30_000_000_000.0, ways_to_win=ways_jp1,
            probability=ways_jp1 / total_comb, matches_main=6, matches_special=-1, taxable=True
        ),
        PrizeTierRule(
            tier_id="jackpot_2", name="Jackpot 2 (Special)", tier_type="variable",
            min_or_fixed_amount=3_000_000_000.0, ways_to_win=ways_jp2,
            probability=ways_jp2 / total_comb, matches_main=5, matches_special=1, taxable=True
        ),
        PrizeTierRule(
            tier_id="giai_nhat", name="Giải Nhất", tier_type="fixed",
            min_or_fixed_amount=40_000_000.0, ways_to_win=ways_nhat,
            probability=ways_nhat / total_comb, matches_main=5, matches_special=0, taxable=True
        ),
        PrizeTierRule(
            tier_id="giai_nhi", name="Giải Nhì", tier_type="fixed",
            min_or_fixed_amount=500_000.0, ways_to_win=ways_nhi,
            probability=ways_nhi / total_comb, matches_main=4, matches_special=-1, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_ba", name="Giải Ba", tier_type="fixed",
            min_or_fixed_amount=50_000.0, ways_to_win=ways_ba,
            probability=ways_ba / total_comb, matches_main=3, matches_special=-1, taxable=False
        ),
    ]

    return GameRule(
        game_id="power_655",
        display_name="Power 6/55",
        main_pool_size=pool,
        main_pick_count=pick,
        special_ball_rules={
            "has_special": True,
            "special_pool_size": 49,
            "special_pick_count": 1,
            "role": "Drawn from remaining balls; required for Jackpot 2"
        },
        ticket_price=10_000.0,
        total_combinations=total_comb,
        prize_tiers=tiers,
        effective_from="2017-08-01",
        effective_to=None,
        rule_version="power_655_v1",
        official_source="https://vietlott.vn/vi/choi/power-6-55/cach-choi",
        verified_at="2026-07-01",
        ev_status="VERIFIED"
    )

def _build_power_535_rules() -> GameRule:
    """Official Vietlott Lotto 5/35 Game Rule Specification.
    
    Verified Structure (LOTTO_535_CURRENT_2026):
    - 5 main numbers chosen from 01 to 35 (C(35, 5) = 324,632).
    - 1 special number chosen from 01 to 12 (C(12, 1) = 12 independent pool).
    - Total ticket combination space: 324,632 * 12 = 3,895,584.
    
    Prize Tiers (Normal Draw):
    1. Jackpot (Độc Đắc): 5 main + special (1 way)
    2. Giải Nhất:         5 main (no special) (11 ways, 10,000,000 VND)
    3. Giải Nhì:          4 main + special (150 ways, 5,000,000 VND)
    4. Giải Ba:           4 main (no special) (1,650 ways, 500,000 VND)
    5. Giải Tư:           3 main + special (4,350 ways, 100,000 VND)
    6. Giải Năm:          3 main (no special) (47,850 ways, 30,000 VND)
    7. Giải Khuyến Khích: (0..2 main) + special (320,131 ways, 10,000 VND)
    """
    main_pool, main_pick = 35, 5
    spec_pool, spec_pick = 12, 1
    total_main = math.comb(main_pool, main_pick)  # 324,632
    total_comb = total_main * spec_pool           # 3,895,584

    # Outcome derivation:
    # m = 5: C(5,5)*C(30,0) = 1
    # m = 4: C(5,4)*C(30,1) = 5 * 30 = 150
    # m = 3: C(5,3)*C(30,2) = 10 * 435 = 4,350
    # m = 2: C(5,2)*C(30,3) = 10 * 4,060 = 40,600
    # m = 1: C(5,1)*C(30,4) = 5 * 27,405 = 137,025
    # m = 0: C(5,0)*C(30,5) = 1 * 142,506 = 142,506
    #
    # Special match adds factor of 1; non-match adds factor of 11.
    ways_jp = 1 * 1                     # 1
    ways_nhat = 1 * 11                  # 11
    ways_nhi = 150 * 1                  # 150
    ways_ba = 150 * 11                  # 1,650
    ways_tu = 4350 * 1                  # 4,350
    ways_nam = 4350 * 11                # 47,850
    ways_kk = (40600 + 137025 + 142506) * 1  # 320,131

    tiers = [
        PrizeTierRule(
            tier_id="jackpot", name="Giải Độc Đắc", tier_type="variable",
            min_or_fixed_amount=6_000_000_000.0, ways_to_win=ways_jp,
            probability=ways_jp / total_comb, matches_main=5, matches_special=1, taxable=True
        ),
        PrizeTierRule(
            tier_id="giai_nhat", name="Giải Nhất", tier_type="fixed",
            min_or_fixed_amount=10_000_000.0, ways_to_win=ways_nhat,
            probability=ways_nhat / total_comb, matches_main=5, matches_special=0, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_nhi", name="Giải Nhì", tier_type="fixed",
            min_or_fixed_amount=5_000_000.0, ways_to_win=ways_nhi,
            probability=ways_nhi / total_comb, matches_main=4, matches_special=1, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_ba", name="Giải Ba", tier_type="fixed",
            min_or_fixed_amount=500_000.0, ways_to_win=ways_ba,
            probability=ways_ba / total_comb, matches_main=4, matches_special=0, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_tu", name="Giải Tư", tier_type="fixed",
            min_or_fixed_amount=100_000.0, ways_to_win=ways_tu,
            probability=ways_tu / total_comb, matches_main=3, matches_special=1, taxable=False
        ),
        PrizeTierRule(
            tier_id="giai_nam", name="Giải Năm", tier_type="fixed",
            min_or_fixed_amount=30_000.0, ways_to_win=ways_nam,
            probability=ways_nam / total_comb, matches_main=3, matches_special=0, taxable=False
        ),
        PrizeTierRule(
            tier_id="khuyen_khich", name="Giải Khuyến Khích", tier_type="fixed",
            min_or_fixed_amount=10_000.0, ways_to_win=ways_kk,
            probability=ways_kk / total_comb, matches_main=-1, matches_special=1, taxable=False
        ),
    ]

    return GameRule(
        game_id="power_535",
        display_name="Lotto 5/35",
        main_pool_size=main_pool,
        main_pick_count=main_pick,
        special_ball_rules={
            "has_special": True,
            "special_pool_size": spec_pool,
            "special_pick_count": spec_pick,
            "selection_type": "INDEPENDENT_POOL",
            "special_pool_range": [1, 12]
        },
        ticket_price=10_000.0,
        total_combinations=total_comb,
        prize_tiers=tiers,
        effective_from="2025-06-01",
        effective_to=None,
        rule_version="LOTTO_535_CURRENT_2026",
        official_source="https://vietlott.vn/vi/choi/lotto-5-35/gioi-thieu-san-pham",
        verified_at="2026-07-01",
        ev_status="VERIFIED"
    )

GAME_RULES: Dict[str, GameRule] = {
    "power_645": _build_mega_645_rules(),
    "power_655": _build_power_655_rules(),
    "power_535": _build_power_535_rules(),
}

def get_game_rule(game_key: str) -> GameRule:
    """Retrieves verified game rule specification or raises KeyError."""
    if game_key not in GAME_RULES:
        raise KeyError(f"No game rule configured for {game_key}")
    return GAME_RULES[game_key]

def get_lotto_535_outcome_space() -> List[Dict[str, Any]]:
    """Derives full, mutually exclusive outcome space for Lotto 5/35.
    
    12 outcomes across (main_matches, special_match):
    Outcome probability mass strictly sums to 1.0.
    """
    rule = get_game_rule("power_535")
    total_combs = rule.total_combinations # 3,895,584
    outcomes = []

    prize_map = {
        (5, True):  ("jackpot", "Giải Độc Đắc", 6_000_000_000.0, "variable"),
        (5, False): ("giai_nhat", "Giải Nhất", 10_000_000.0, "fixed"),
        (4, True):  ("giai_nhi", "Giải Nhì", 5_000_000.0, "fixed"),
        (4, False): ("giai_ba", "Giải Ba", 500_000.0, "fixed"),
        (3, True):  ("giai_tu", "Giải Tư", 100_000.0, "fixed"),
        (3, False): ("giai_nam", "Giải Năm", 30_000.0, "fixed"),
        (2, True):  ("khuyen_khich", "Giải Khuyến Khích", 10_000.0, "fixed"),
        (1, True):  ("khuyen_khich", "Giải Khuyến Khích", 10_000.0, "fixed"),
        (0, True):  ("khuyen_khich", "Giải Khuyến Khích", 10_000.0, "fixed"),
        (2, False): ("no_prize", "Không trúng", 0.0, "none"),
        (1, False): ("no_prize", "Không trúng", 0.0, "none"),
        (0, False): ("no_prize", "Không trúng", 0.0, "none"),
    }

    for m in range(5, -1, -1):
        main_ways = math.comb(5, m) * math.comb(30, 5 - m)
        for s in (True, False):
            spec_ways = 1 if s else 11
            total_ways = main_ways * spec_ways
            prob_frac = Fraction(total_ways, total_combs)
            tier_id, tier_name, default_prize, prize_type = prize_map[(m, s)]

            outcomes.append({
                "main_matches": m,
                "special_match": s,
                "outcome_tuple": (m, s),
                "ways_to_win": total_ways,
                "probability": float(prob_frac),
                "probability_fraction": str(prob_frac),
                "tier_id": tier_id,
                "tier_name": tier_name,
                "default_prize": default_prize,
                "prize_type": prize_type,
                "is_winning": tier_id != "no_prize"
            })

    return outcomes
