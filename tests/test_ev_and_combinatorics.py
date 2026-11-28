import unittest
import math
from lotto_lab.ev import exact_combinatorics, calculate_expected_value

class TestEVAndCombinatorics(unittest.TestCase):
    def test_exact_combinatorics_probabilities_sum_to_one(self):
        for gk in ["power_645", "power_655", "power_535"]:
            comb = exact_combinatorics(gk)
            total_prob = sum(t["probability"] for t in comb["exact_probabilities"].values())
            self.assertTrue(math.isclose(total_prob, 1.0, rel_tol=1e-7), f"{gk} probs sum to {total_prob}")

    def test_expected_value_tax_deduction(self):
        # When jackpot is very large, net EV must be strictly lower than gross EV due to 10% PIT tax
        ev_data = calculate_expected_value("power_645", advertised_jackpot=100000000000) # 100 Billion VND
        self.assertLess(ev_data["net_expected_payout_after_tax"], ev_data["gross_expected_payout"])
        self.assertIn("return_to_player_net_pct", ev_data)

if __name__ == '__main__':
    unittest.main()
