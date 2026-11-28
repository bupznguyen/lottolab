import unittest
import sqlite3
import tempfile
from pathlib import Path
from lotto_lab.migrations import migrate

class TestMigrations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp.close()
        
    def tearDown(self):
        Path(self.tmp.name).unlink(missing_ok=True)
        Path(self.tmp.name + "-wal").unlink(missing_ok=True)
        Path(self.tmp.name + "-shm").unlink(missing_ok=True)
        
    def test_migration_from_v1(self):
        con = sqlite3.connect(self.tmp.name)
        con.executescript("""
            CREATE TABLE draws (
                game TEXT, draw_id TEXT, draw_date TEXT, numbers_json TEXT, bonus_json TEXT, source TEXT, raw_hash TEXT, inserted_at TEXT
            );
            INSERT INTO draws VALUES ('g1', '1', '2026-01-01', '[1,2,3]', '[]', 'src', 'hash1', 'now');
            CREATE TABLE predictions (
                id INTEGER PRIMARY KEY, game TEXT, target_draw_id TEXT, created_at TEXT, method TEXT, numbers_json TEXT, model_version TEXT, input_hash TEXT, notes TEXT
            );
            INSERT INTO predictions VALUES (1, 'g1', '2', 'now', 'm1', '[4,5]', 'v1', 'hash2', '');
        """)
        con.execute("PRAGMA user_version = 0")
        con.commit()
        con.close()
            
        migrate(Path(self.tmp.name))
        
        con = sqlite3.connect(self.tmp.name)
        try:
            ver = con.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(ver, 3)
            
            obs = con.execute("SELECT * FROM draw_observations").fetchall()
            self.assertEqual(len(obs), 1)
            
            ledg = con.execute("SELECT * FROM prediction_ledger").fetchall()
            self.assertEqual(len(ledg), 1)
        finally:
            con.close()

if __name__ == '__main__':
    unittest.main()
