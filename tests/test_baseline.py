import unittest
import math
from lotto_lab.baseline import theoretical_baseline, empirical_baseline

class TestBaseline(unittest.TestCase):
    def test_theoretical_baseline_probs(self):
        tb = theoretical_baseline("power_655")
        s = sum(tb["probs"].values())
        self.assertTrue(math.isclose(s, 1.0, rel_tol=1e-7), f"Probs sum to {s}")
        
    def test_empirical_baseline_deterministic(self):
        target = {"id": "1", "date": "2026-01-01", "numbers": [1,2,3,4,5,6]}
        e1 = empirical_baseline("power_645", target, "hashX", "run1", simulations=100)
        e2 = empirical_baseline("power_645", target, "hashX", "run1", simulations=100)
        self.assertEqual(e1["mean_matches"], e2["mean_matches"])
        
if __name__ == '__main__':
    unittest.main()
