import unittest
import math
from fractions import Fraction
from lotto_lab.game_rules import get_lotto_535_outcome_space, get_game_rule
from lotto_lab.ev import exact_combinatorics

class TestLotto535ProbabilityMass(unittest.TestCase):
    def test_bivariate_outcomes_sum_to_one(self):
        outcomes = get_lotto_535_outcome_space()
        self.assertEqual(len(outcomes), 12)

        total_ways = sum(o["ways_to_win"] for o in outcomes)
        self.assertEqual(total_ways, 3895584)

        prob_sum_frac = sum(Fraction(o["probability_fraction"]) for o in outcomes)
        self.assertEqual(prob_sum_frac, 1)

        prob_sum_float = sum(o["probability"] for o in outcomes)
        self.assertAlmostEqual(prob_sum_float, 1.0, places=12)

    def test_no_overlapping_outcomes(self):
        outcomes = get_lotto_535_outcome_space()
        tuples = [o["outcome_tuple"] for o in outcomes]
        self.assertEqual(len(tuples), len(set(tuples)), "Outcomes must be mutually exclusive with no duplicate tuples")

    def test_winning_vs_non_winning_partition(self):
        outcomes = get_lotto_535_outcome_space()
        winning = [o for o in outcomes if o["is_winning"]]
        non_winning = [o for o in outcomes if not o["is_winning"]]

        win_ways = sum(o["ways_to_win"] for o in winning)
        lose_ways = sum(o["ways_to_win"] for o in non_winning)

        # Winning ways breakdown:
        # Jackpot: 1
        # Giai Nhat: 11
        # Giai Nhi: 150
        # Giai Ba: 1,650
        # Giai Tu: 4,350
        # Giai Nam: 47,850
        # Khuyen Khich: 40,600 + 137,025 + 142,506 = 320,131
        # Total winning ways: 374,143
        self.assertEqual(win_ways, 374143)
        # Non-winning ways: 446,600 + 1,507,275 + 1,567,566 = 3,521,441
        self.assertEqual(lose_ways, 3521441)
        self.assertEqual(win_ways + lose_ways, 3895584)

    def test_exact_combinatorics_integration(self):
        comb = exact_combinatorics("power_535")
        self.assertEqual(comb["total_combinations"], 3895584)
        self.assertIn("bivariate_outcomes", comb)
        self.assertEqual(len(comb["bivariate_outcomes"]), 12)
        self.assertAlmostEqual(comb["bivariate_probability_sum"], 1.0, places=12)

if __name__ == '__main__':
    unittest.main()
