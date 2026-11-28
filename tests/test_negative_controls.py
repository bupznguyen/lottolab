import unittest
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.config import GAMES
from lotto_lab.engine import ModelRegistry
from lotto_lab.baseline import theoretical_baseline

class TestNegativeControls(unittest.TestCase):
    def test_controls_generate_valid_tickets(self):
        for gk in GAMES:
            cfg = GAMES[gk]
            fixed = ModelRegistry.get_model("fixed_control")([], gk)
            self.assertEqual(len(fixed), cfg.choose)
            self.assertEqual(len(set(fixed)), cfg.choose)
            self.assertTrue(all(1 <= n <= cfg.maximum for n in fixed))

            rnd = ModelRegistry.get_model("hash_random_control")([], gk, seed_material="draw_1")
            self.assertEqual(len(rnd), cfg.choose)
            self.assertEqual(len(set(rnd)), cfg.choose)
            self.assertTrue(all(1 <= n <= cfg.maximum for n in rnd))

    def test_negative_controls_do_not_beat_baseline(self):
        # Generate 100 mock targets
        import random
        cfg = GAMES["power_645"]
        rng = random.Random(777)
        targets = [rng.sample(range(1, cfg.maximum + 1), cfg.choose) for _ in range(100)]
        
        fixed_fn = ModelRegistry.get_model("fixed_control")
        rnd_fn = ModelRegistry.get_model("hash_random_control")
        
        fixed_hits = [len(set(fixed_fn([], "power_645")).intersection(t)) for t in targets]
        rnd_hits = [len(set(rnd_fn([], "power_645", seed_material=str(i))).intersection(t)) for i, t in enumerate(targets)]
        
        theo_mean = theoretical_baseline("power_645")["mean_matches"]
        
        fixed_mean = sum(fixed_hits) / len(fixed_hits)
        rnd_mean = sum(rnd_hits) / len(rnd_hits)
        
        # In 100 random draws, delta should be within normal statistical variance (<= 0.3)
        self.assertAlmostEqual(fixed_mean, theo_mean, delta=0.35)
        self.assertAlmostEqual(rnd_mean, theo_mean, delta=0.35)

if __name__ == '__main__':
    unittest.main()
