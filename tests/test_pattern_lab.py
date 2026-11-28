import unittest
import random
from lotto_lab.pattern_lab import HYPOTHESES, falsify_pattern

class TestPatternLab(unittest.TestCase):
    def test_hypotheses_pick_valid_combinations(self):
        rng = random.Random(303)
        mock_train = [{"numbers": sorted(rng.sample(range(1, 46), 6))} for _ in range(50)]

        for hyp_id, hyp_info in HYPOTHESES.items():
            picker = hyp_info["picker"]
            ticket = picker(mock_train, "power_645")
            self.assertEqual(len(ticket), 6, f"Hypothesis {hyp_id} did not pick 6 numbers")
            self.assertEqual(len(set(ticket)), 6, f"Hypothesis {hyp_id} had duplicates")
            self.assertTrue(all(1 <= n <= 45 for n in ticket))

    def test_falsify_pattern_execution(self):
        rng = random.Random(404)
        mock_draws = [{"numbers": sorted(rng.sample(range(1, 46), 6))} for _ in range(120)]
        res = falsify_pattern("power_645", mock_draws, "hot_numbers", min_train=50, max_tests=30)
        self.assertIn("verdict", res)
        self.assertIn("ci_95", res)
        self.assertIn(res["verdict"], ["NO_DETECTED_EDGE", "HISTORICAL_EDGE_CANDIDATE", "UNDERPERFORMS_RANDOM", "INSUFFICIENT_SAMPLE"])

if __name__ == '__main__':
    unittest.main()
