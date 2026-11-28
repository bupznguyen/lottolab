import unittest
import tempfile
from pathlib import Path
from lotto_lab.db import Database

class TestLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        self.db = Database(self.tmp.name)
        
    def tearDown(self):
        Path(self.tmp.name).unlink(missing_ok=True)
        Path(self.tmp.name + "-wal").unlink(missing_ok=True)
        Path(self.tmp.name + "-shm").unlink(missing_ok=True)
        
    def test_ledger_append_and_verify(self):
        self.db.save_prediction_ledger("game1", "10", "model_x", "1.0", {}, [1,2,3])
        self.db.save_prediction_ledger("game1", "11", "model_x", "1.0", {}, [4,5,6])
        self.assertTrue(self.db.verify_ledger_chain("game1"))
        
    def test_ledger_tamper(self):
        self.db.save_prediction_ledger("game1", "10", "model_x", "1.0", {}, [1,2,3])
        
        # SQLite trigger prevents normal UPDATE. But we bypass trigger by dropping it for the test
        with self.db.connect() as con:
            con.execute("DROP TRIGGER prevent_update_ledger")
            con.execute("UPDATE prediction_ledger SET target_draw = '999' WHERE ledger_id = 1")
            
        self.assertFalse(self.db.verify_ledger_chain("game1"))

if __name__ == '__main__':
    unittest.main()
