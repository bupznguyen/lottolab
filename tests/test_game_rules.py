import unittest
import math
from lotto_lab.game_rules import get_game_rule, GAME_RULES

class TestGameRules(unittest.TestCase):
    def test_mega_645_rules(self):
        rule = get_game_rule("power_645")
        self.assertEqual(rule.game_key, "power_645")
        self.assertEqual(rule.ev_status, "VERIFIED")
        self.assertEqual(rule.main_pool_size, 45)
        self.assertEqual(rule.main_pick_count, 6)
        self.assertEqual(rule.ticket_price, 10000)
        self.assertEqual(rule.total_combinations, math.comb(45, 6))
        self.assertEqual(rule.total_combinations, 8145060)

        # 4 official prize tiers
        self.assertEqual(len(rule.prize_tiers), 4)
        tier_ids = [t.tier_id for t in rule.prize_tiers]
        self.assertEqual(tier_ids, ["jackpot", "giai_nhat", "giai_nhi", "giai_ba"])

        jackpot_tier = rule.prize_tiers[0]
        self.assertEqual(jackpot_tier.ways_to_win, 1)
        self.assertEqual(jackpot_tier.min_or_fixed_amount, 12000000000)

        nhat_tier = rule.prize_tiers[1]
        self.assertEqual(nhat_tier.ways_to_win, 234)
        self.assertEqual(nhat_tier.min_or_fixed_amount, 10000000)

        nhi_tier = rule.prize_tiers[2]
        self.assertEqual(nhi_tier.ways_to_win, 11115)
        self.assertEqual(nhi_tier.min_or_fixed_amount, 300000)

        ba_tier = rule.prize_tiers[3]
        self.assertEqual(ba_tier.ways_to_win, 182780)
        self.assertEqual(ba_tier.min_or_fixed_amount, 30000)

    def test_power_655_rules(self):
        rule = get_game_rule("power_655")
        self.assertEqual(rule.game_key, "power_655")
        self.assertEqual(rule.ev_status, "VERIFIED")
        self.assertEqual(rule.main_pool_size, 55)
        self.assertEqual(rule.main_pick_count, 6)
        self.assertEqual(rule.ticket_price, 10000)
        self.assertEqual(rule.total_combinations, math.comb(55, 6))
        self.assertEqual(rule.total_combinations, 28989675)

        # 5 official prize tiers
        self.assertEqual(len(rule.prize_tiers), 5)
        tier_ids = [t.tier_id for t in rule.prize_tiers]
        self.assertEqual(tier_ids, ["jackpot_1", "jackpot_2", "giai_nhat", "giai_nhi", "giai_ba"])

        jp1 = rule.prize_tiers[0]
        self.assertEqual(jp1.ways_to_win, 1)
        self.assertEqual(jp1.min_or_fixed_amount, 30000000000)

        jp2 = rule.prize_tiers[1]
        self.assertEqual(jp2.ways_to_win, 6)
        self.assertEqual(jp2.min_or_fixed_amount, 3000000000)

        nhat = rule.prize_tiers[2]
        self.assertEqual(nhat.ways_to_win, 288)
        self.assertEqual(nhat.min_or_fixed_amount, 40000000)

        nhi = rule.prize_tiers[3]
        self.assertEqual(nhi.ways_to_win, 17640)
        self.assertEqual(nhi.min_or_fixed_amount, 500000)

        ba = rule.prize_tiers[4]
        self.assertEqual(ba.ways_to_win, 368480)
        self.assertEqual(ba.min_or_fixed_amount, 50000)

    def test_lotto_535_rules_verified_status(self):
        rule = get_game_rule("power_535")
        self.assertEqual(rule.game_key, "power_535")
        self.assertEqual(rule.ev_status, "VERIFIED")
        self.assertEqual(rule.rule_version, "LOTTO_535_CURRENT_2026")
        self.assertEqual(rule.main_pool_size, 35)
        self.assertEqual(rule.main_pick_count, 5)
        self.assertEqual(rule.total_combinations, 3895584)
        self.assertEqual(len(rule.prize_tiers), 7)

if __name__ == '__main__':
    unittest.main()
