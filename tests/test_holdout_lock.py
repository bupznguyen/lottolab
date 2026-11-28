import unittest
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.config import GAMES
from lotto_lab.db import Database

class TestHoldoutLock(unittest.TestCase):
    def test_holdout_split_and_isolation(self):
        db = Database(ROOT / "data" / "lottolab.db")
        draws = db.list_draws("power_645", ascending=True)
        if len(draws) < 100:
            self.skipTest("Not enough draws in database")
            
        train_ratio = 0.70
        train_idx = int(len(draws) * train_ratio)
        train_set = draws[:train_idx]
        holdout_set = draws[train_idx:]
        
        self.assertGreaterEqual(len(holdout_set), 50)
        self.assertEqual(len(train_set) + len(holdout_set), len(draws))
        
        # Verify holdout set is strictly chronologically after train_set
        latest_train_date = train_set[-1]["date"]
        earliest_holdout_date = holdout_set[0]["date"]
        self.assertLessEqual(latest_train_date, earliest_holdout_date)
        
        # Verify no draw in holdout appears in train set
        train_ids = {d["id"] for d in train_set}
        for hd in holdout_set:
            self.assertNotIn(hd["id"], train_ids)

if __name__ == '__main__':
    unittest.main()
