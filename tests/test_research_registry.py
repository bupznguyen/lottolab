import unittest
import tempfile
import sqlite3
from pathlib import Path
from lotto_lab.db import Database
from lotto_lab.research_registry import ResearchRegistry

class TestResearchRegistry(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.db = Database(self.tmp.name)
        self.registry = ResearchRegistry(self.db)

    def tearDown(self):
        Path(self.tmp.name).unlink(missing_ok=True)
        Path(self.tmp.name + "-wal").unlink(missing_ok=True)
        Path(self.tmp.name + "-shm").unlink(missing_ok=True)

    def test_experiment_append_only_trigger(self):
        self.registry.log_experiment(
            game="power_645",
            model_id="frequency_shrinkage_v1",
            model_version="1.0",
            parameters={"k": 1},
            dataset_hash="hash_a",
            protocol_hash="proto_a",
            metrics={"delta": 0.01},
            verdict="NO_DETECTED_EDGE"
        )
        self.assertEqual(self.registry.count_experiments(), 1)

        # Trigger should prevent update
        with self.db.connect() as con:
            with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
                con.execute("UPDATE research_experiments SET verdict='CHEAT' WHERE experiment_id=1")

    def test_forward_prediction_lifecycle(self):
        # Insert a draw observation first
        self.db.insert_observation("power_645", "100", "2026-01-01", [1,2,3,4,5,6], [], 0.0, "p1", "", {})
        
        # Create pending forward prediction for draw 101
        rec = self.registry.create_forward_prediction("power_645", "101", "m1", "1.0", {}, [1,2,3,4,5,6])
        self.assertEqual(rec["status"], "PENDING_RESULT")

        # Now import actual draw result for draw 101
        self.db.insert_observation("power_645", "101", "2026-01-03", [1,2,3,10,20,30], [], 0.0, "p1", "", {})

        # Evaluate forward prediction
        evaluated = self.registry.evaluate_pending_forward_predictions("power_645")
        self.assertEqual(len(evaluated), 1)
        self.assertEqual(evaluated[0]["target_draw"], "101")
        self.assertEqual(evaluated[0]["hits"], 3)

if __name__ == '__main__':
    unittest.main()
