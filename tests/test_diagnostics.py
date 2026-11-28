import unittest
import math
from lotto_lab.diagnostics import DiagnosticsSuite
from lotto_lab.multiple_testing import holm_bonferroni

class TestDiagnostics(unittest.TestCase):
    def test_holm_bonferroni_step_down(self):
        p_vals = [0.01, 0.04, 0.03, 0.20]
        res = holm_bonferroni(p_vals, alpha=0.05)
        self.assertEqual(len(res), 4)
        # Ranks should be 1, 3, 2, 4
        self.assertEqual(res[0]["rank"], 1) # 0.01 is rank 1
        self.assertEqual(res[3]["rank"], 4) # 0.20 is rank 4
        # Rank 1 threshold is 0.05 / 4 = 0.0125. 0.01 <= 0.0125 -> Significant
        self.assertTrue(res[0]["significant"])
        # 0.20 is not significant
        self.assertFalse(res[3]["significant"])

    def test_diagnostics_suite_structure(self):
        # Create 60 mock draws
        draws = []
        for i in range(60):
            draws.append({
                "game": "power_645",
                "id": str(i + 1),
                "date": f"2026-01-{(i % 25) + 1:02d}",
                "numbers": [(j * 7 + i) % 45 + 1 for j in range(6)]
            })
            # Ensure unique sorted numbers
            draws[-1]["numbers"] = sorted(list(set(draws[-1]["numbers"])))
            while len(draws[-1]["numbers"]) < 6:
                draws[-1]["numbers"].append((len(draws[-1]["numbers"]) * 5) % 45 + 1)
                draws[-1]["numbers"] = sorted(list(set(draws[-1]["numbers"])))

        suite = DiagnosticsSuite("power_645", draws)
        res = suite.run_all()
        self.assertIn("tests", res)
        self.assertGreaterEqual(len(res["tests"]), 10)
        for t in res["tests"]:
            self.assertIn("metric", t)
            self.assertIn("observed", t)
            self.assertIn("expected", t)
            self.assertIn("effect_size", t)
            self.assertIn("interpretation", t)
            self.assertIn(t["interpretation"], [
                "CONSISTENT_WITH_RANDOM_VARIATION",
                "POSSIBLE_ANOMALY",
                "INSUFFICIENT_SAMPLE"
            ])

if __name__ == '__main__':
    unittest.main()
