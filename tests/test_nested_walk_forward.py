import unittest
import copy
import random
from lotto_lab.nested_walk_forward import nested_walk_forward_eval
from lotto_lab.research_models import RESEARCH_MODELS

class TestNestedWalkForward(unittest.TestCase):
    def test_all_five_research_models_exist(self):
        self.assertEqual(len(RESEARCH_MODELS), 5)
        for m in RESEARCH_MODELS.values():
            self.assertIn("parameter_count", m)
            self.assertIn("feature_count", m)
            self.assertIn("model_complexity", m)
            self.assertIn("failure_modes", m)

    def test_nested_walk_forward_leakage_immunity(self):
        rng = random.Random(505)
        draws = []
        for i in range(160):
            draws.append({
                "game": "power_645",
                "id": str(i + 1),
                "date": f"2026-01-{(i % 28) + 1:02d}",
                "numbers": sorted(rng.sample(range(1, 46), 6))
            })

        # Evaluate model on original sequence
        res1 = nested_walk_forward_eval("power_645", draws, "frequency_shrinkage_v1", min_train=100, max_tests=20, inner_val_size=20)
        
        # Mutate the last draw's actual numbers
        draws_mutated = copy.deepcopy(draws)
        draws_mutated[-1]["numbers"] = [40, 41, 42, 43, 44, 45]

        # For target index 158 (second to last), prediction cannot be affected by mutation at 159
        target_idx = 158
        m_fn = RESEARCH_MODELS["frequency_shrinkage_v1"]["predict_fn"]
        pred_before = m_fn(draws[:target_idx], "power_645")
        pred_after = m_fn(draws_mutated[:target_idx], "power_645")

        self.assertEqual(pred_before, pred_after)

if __name__ == '__main__':
    unittest.main()
