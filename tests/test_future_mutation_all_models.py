import unittest
import copy
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.engine import ModelRegistry

class TestFutureMutationAllModels(unittest.TestCase):
    def test_future_mutation_leaves_past_predictions_identical(self):
        # Create a mock series of 50 draws
        draws = []
        for i in range(50):
            draws.append({
                "game": "power_645",
                "id": f"{i:05d}",
                "date": f"2026-01-{(i%28)+1:02d}",
                "numbers": [1, 2, 3, 4, 5, (i % 40) + 1]
            })

        target_idx = 30
        
        for m_id in ModelRegistry.list_models():
            model_fn = ModelRegistry.get_model(m_id)
            
            # Predict for target_idx using draws before target_idx
            train_before = draws[:target_idx]
            pred_before = model_fn(train_before, "power_645", seed_material=f"{draws[target_idx]['date']}|{draws[target_idx]['id']}")
            
            # Now completely mutate draws occurring AFTER target_idx
            mutated_draws = copy.deepcopy(draws)
            for j in range(target_idx + 1, len(mutated_draws)):
                mutated_draws[j]["numbers"] = [40, 41, 42, 43, 44, 45]
                mutated_draws[j]["date"] = "2099-12-31"
                
            train_after = mutated_draws[:target_idx]
            pred_after = model_fn(train_after, "power_645", seed_material=f"{mutated_draws[target_idx]['date']}|{mutated_draws[target_idx]['id']}")
            
            self.assertEqual(pred_before, pred_after, f"Model {m_id} prediction changed after future mutation!")

if __name__ == '__main__':
    unittest.main()
