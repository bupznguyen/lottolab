import unittest
import math
from lotto_lab.game_rules import get_game_rule

class TestPrizeProbabilities(unittest.TestCase):
    def test_mega_645_probabilities(self):
        rule = get_game_rule("power_645")
        total_combs = rule.total_combinations # 8,145,060
        self.assertEqual(total_combs, 8145060)

        # Check each tier probability
        ways_sum = 0
        prob_sum = 0.0
        for tier in rule.prize_tiers:
            self.assertGreater(tier.probability, 0.0)
            self.assertLessEqual(tier.probability, 1.0)
            self.assertAlmostEqual(tier.probability, tier.ways_to_win / total_combs, places=10)
            ways_sum += tier.ways_to_win
            prob_sum += tier.probability

        # Sum of winning ticket combinations
        self.assertEqual(ways_sum, 1 + 234 + 11115 + 182780)
        self.assertEqual(ways_sum, 194130)
        # Winning probability must be <= 1.0 (specifically ~0.02383 or 1 in ~41.95)
        self.assertLess(prob_sum, 1.0)
        self.assertAlmostEqual(prob_sum, 194130 / 8145060, places=8)

    def test_power_655_probabilities(self):
        rule = get_game_rule("power_655")
        total_combs = rule.total_combinations # 28,989,675
        self.assertEqual(total_combs, 28989675)

        ways_sum = 0
        prob_sum = 0.0
        for tier in rule.prize_tiers:
            self.assertGreater(tier.probability, 0.0)
            self.assertLessEqual(tier.probability, 1.0)
            self.assertAlmostEqual(tier.probability, tier.ways_to_win / total_combs, places=10)
            ways_sum += tier.ways_to_win
            prob_sum += tier.probability

        # Sum of winning combinations
        # Jackpot 1: 1
        # Jackpot 2: C(6,5) * 1 = 6
        # Giai Nhat: C(6,5) * 48 = 288
        # Giai Nhi: C(6,4) * C(49,2) = 15 * 1176 = 17,640
        # Giai Ba: C(6,3) * C(49,3) = 20 * 18424 = 368,480
        self.assertEqual(ways_sum, 1 + 6 + 288 + 17640 + 368480)
        self.assertEqual(ways_sum, 386415)
        self.assertLess(prob_sum, 1.0)
        self.assertAlmostEqual(prob_sum, 386415 / 28989675, places=8)

    def test_power_655_jackpot_mutually_exclusive(self):
        # Notice Jackpot 2 and Giai Nhat partition the 5-match space:
        # Total 5-match combinations in 6/55: C(6,5) * C(49,1) = 6 * 49 = 294.
        # Jackpot 2 takes the special bonus ball match: 6 * 1 = 6.
        # Giai Nhat takes the remaining non-special balls: 6 * 48 = 288.
        # 6 + 288 = 294. Perfect partition!
        total_5_match = math.comb(6, 5) * math.comb(49, 1)
        self.assertEqual(total_5_match, 294)
        rule = get_game_rule("power_655")
        jp2_ways = next(t.ways_to_win for t in rule.prize_tiers if t.tier_id == "jackpot_2")
        nhat_ways = next(t.ways_to_win for t in rule.prize_tiers if t.tier_id == "giai_nhat")
        self.assertEqual(jp2_ways + nhat_ways, total_5_match)

if __name__ == '__main__':
    unittest.main()
