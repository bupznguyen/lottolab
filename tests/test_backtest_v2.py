import unittest
from lotto_lab.engine import walk_forward_backtest

class TestBacktestV2(unittest.TestCase):
    def test_strict_leakage_prevention(self):
        # We need mock draws to ensure that modifying the future doesn't affect past predictions
        draws = []
        for i in range(120):
            draws.append({
                "game": "power_645",
                "id": str(i),
                "date": f"2026-01-{(i%30)+1:02d}",
                "numbers": [1,2,3,4,5, (i%45)+1]
            })
            
        res1 = walk_forward_backtest(draws, "power_645", "balanced", "v0.1", min_train=100, max_tests=20, sims=10)
        p1 = [r["prediction"] for r in res1["results"]]
        
        # Mutate the last draw's data, it should not change the prediction for the second to last draw
        draws[-1]["numbers"] = [10,20,30,40,41,42]
        res2 = walk_forward_backtest(draws, "power_645", "balanced", "v0.1", min_train=100, max_tests=20, sims=10)
        p2 = [r["prediction"] for r in res2["results"]]
        
        # The prediction for index 118 (which targets target_draw 118) only uses 0..117
        # Index 119 uses 0..118.
        # Since we mutated 119 (the last one), prediction for 119 itself should change if it relies on target,
        # but the prediction function ONLY gets train set. So prediction for 119 shouldn't change!
        self.assertEqual(p1, p2)

if __name__ == '__main__':
    unittest.main()
