import unittest
import random
from lotto_lab.monte_carlo import run_monte_carlo_lab, extract_patterns

class TestMonteCarlo(unittest.TestCase):
    def test_monte_carlo_deterministic(self):
        rng = random.Random(101)
        mock_draws = [{"numbers": sorted(rng.sample(range(1, 46), 6))} for _ in range(50)]

        res1 = run_monte_carlo_lab("power_645", mock_draws, simulations=50, seed=42)
        res2 = run_monte_carlo_lab("power_645", mock_draws, simulations=50, seed=42)

        self.assertEqual(res1["verdict"], res2["verdict"])
        for k in res1["comparisons"]:
            self.assertEqual(res1["comparisons"][k]["observed"], res2["comparisons"][k]["observed"])
            self.assertEqual(res1["comparisons"][k]["random_median"], res2["comparisons"][k]["random_median"])
            self.assertEqual(res1["comparisons"][k]["random_95_range"], res2["comparisons"][k]["random_95_range"])

    def test_extract_patterns_keys(self):
        rng = random.Random(202)
        mock_draws = [{"numbers": sorted(rng.sample(range(1, 46), 6))} for _ in range(30)]
        p = extract_patterns(mock_draws, "power_645")
        self.assertIn("longest_absence_streak", p)
        self.assertIn("hottest_number_deviation", p)
        self.assertIn("max_draw_overlap_streak", p)

if __name__ == '__main__':
    unittest.main()
