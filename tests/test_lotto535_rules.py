import unittest
import math
from lotto_lab.game_rules import get_game_rule

class TestLotto535Rules(unittest.TestCase):
    def setUp(self):
        self.rule = get_game_rule("power_535")

    def test_basic_specifications(self):
        self.assertEqual(self.rule.game_key, "power_535")
        self.assertEqual(self.rule.rule_version, "LOTTO_535_CURRENT_2026")
        self.assertEqual(self.rule.ev_status, "VERIFIED")
        self.assertEqual(self.rule.main_pool_size, 35)
        self.assertEqual(self.rule.main_pick_count, 5)
        self.assertEqual(self.rule.ticket_price, 10000.0)

    def test_special_ball_explicit_representation(self):
        spec = self.rule.special_ball_rules
        self.assertTrue(spec["has_special"])
        self.assertEqual(spec["special_pool_size"], 12)
        self.assertEqual(spec["special_pick_count"], 1)
        self.assertEqual(spec["selection_type"], "INDEPENDENT_POOL")

    def test_total_combinations(self):
        main_comb = math.comb(35, 5) # 324,632
        expected_total = main_comb * 12 # 3,895,584
        self.assertEqual(self.rule.total_combinations, expected_total)
        self.assertEqual(self.rule.total_combinations, 3895584)

    def test_seven_prize_tiers_mapped(self):
        self.assertEqual(len(self.rule.prize_tiers), 7)
        tier_ids = [t.tier_id for t in self.rule.prize_tiers]
        self.assertEqual(
            tier_ids,
            ["jackpot", "giai_nhat", "giai_nhi", "giai_ba", "giai_tu", "giai_nam", "khuyen_khich"]
        )

    def test_tier_matching_conditions_and_prizes(self):
        tier_dict = {t.tier_id: t for t in self.rule.prize_tiers}

        # 1. Jackpot: 5 main + special
        jp = tier_dict["jackpot"]
        self.assertEqual(jp.matches_main, 5)
        self.assertEqual(jp.matches_special, 1)
        self.assertEqual(jp.ways_to_win, 1)
        self.assertEqual(jp.min_or_fixed_amount, 6000000000.0)
        self.assertEqual(jp.tier_type, "variable")

        # 2. Giai Nhat: 5 main (no special)
        nhat = tier_dict["giai_nhat"]
        self.assertEqual(nhat.matches_main, 5)
        self.assertEqual(nhat.matches_special, 0)
        self.assertEqual(nhat.ways_to_win, 11)
        self.assertEqual(nhat.min_or_fixed_amount, 10000000.0)

        # 3. Giai Nhi: 4 main + special
        nhi = tier_dict["giai_nhi"]
        self.assertEqual(nhi.matches_main, 4)
        self.assertEqual(nhi.matches_special, 1)
        self.assertEqual(nhi.ways_to_win, 150)
        self.assertEqual(nhi.min_or_fixed_amount, 5000000.0)

        # 4. Giai Ba: 4 main (no special)
        ba = tier_dict["giai_ba"]
        self.assertEqual(ba.matches_main, 4)
        self.assertEqual(ba.matches_special, 0)
        self.assertEqual(ba.ways_to_win, 1650)
        self.assertEqual(ba.min_or_fixed_amount, 500000.0)

        # 5. Giai Tu: 3 main + special
        tu = tier_dict["giai_tu"]
        self.assertEqual(tu.matches_main, 3)
        self.assertEqual(tu.matches_special, 1)
        self.assertEqual(tu.ways_to_win, 4350)
        self.assertEqual(tu.min_or_fixed_amount, 100000.0)

        # 6. Giai Nam: 3 main (no special)
        nam = tier_dict["giai_nam"]
        self.assertEqual(nam.matches_main, 3)
        self.assertEqual(nam.matches_special, 0)
        self.assertEqual(nam.ways_to_win, 47850)
        self.assertEqual(nam.min_or_fixed_amount, 30000.0)

        # 7. Giai Khuyen Khich: 0..2 main + special
        kk = tier_dict["khuyen_khich"]
        self.assertEqual(kk.matches_main, -1)
        self.assertEqual(kk.matches_special, 1)
        self.assertEqual(kk.ways_to_win, 320131)
        self.assertEqual(kk.min_or_fixed_amount, 10000.0)

    def test_metadata_fields(self):
        self.assertTrue(self.rule.official_source.startswith("https://vietlott.vn"))
        self.assertEqual(self.rule.verified_at, "2026-07-01")

if __name__ == '__main__':
    unittest.main()
