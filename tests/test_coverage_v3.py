import unittest
from lotto_lab.coverage_v3 import optimize_coverage_v3, compare_portfolios

class TestCoverageV3(unittest.TestCase):
    def test_coverage_v3_optimization(self):
        res = optimize_coverage_v3("power_645", 10, pool_size=200, seed=42)
        self.assertEqual(len(res["tickets"]), 10)
        for t in res["tickets"]:
            self.assertEqual(len(t), 6)
            self.assertEqual(len(set(t)), 6)
        self.assertIn("ball_coverage_pct", res["metrics"])
        self.assertIn("mean_jaccard_similarity", res["metrics"])

    def test_portfolio_comparison(self):
        comp = compare_portfolios("power_645", 8, seed=42)
        self.assertIn("random_portfolio", comp)
        self.assertIn("balanced_portfolio", comp)
        self.assertIn("coverage_portfolio", comp)
        self.assertIn("verdict", comp)

if __name__ == '__main__':
    unittest.main()
