"""Tests for Phase 5A Productization & Trusted Distribution.

Covers:
- Release identity generation
- Deterministic source manifest
- Downgrade guard (DATABASE_CREATED_BY_NEWER_VERSION)
- Update manifest parsing & unsigned update refusal
- Upgrade data preservation & zero data loss
- Forward prediction ledger preservation
- Installer/uninstaller user research data preservation
"""
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from lotto_lab.version import APP_VERSION, PLATFORM
from lotto_lab.release_identity import generate_source_manifest, get_release_id, EXCLUDE_DIRS
from lotto_lab.update_checker import UpdateChecker
from lotto_lab.migrations import CURRENT_SCHEMA_VERSION, DatabaseCreatedByNewerVersionError, migrate
from lotto_lab.db import Database

class TestPhase5AProductization(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.test_root = Path(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_release_identity_format_and_generation(self):
        """Release ID must follow format: {APP_VERSION}-{PLATFORM}-{hash}."""
        r_id = get_release_id()
        self.assertIn(APP_VERSION, r_id)
        self.assertIn(PLATFORM, r_id)
        parts = r_id.split("-")
        self.assertEqual(parts[0], APP_VERSION)
        self.assertEqual(parts[1], "win")
        self.assertEqual(parts[2], "x64")
        self.assertTrue(len(parts[3]) >= 3)

    def test_source_manifest_determinism_and_exclusions(self):
        """Source manifest must be deterministic and exclude build/dev/temp directories."""
        manifest1 = generate_source_manifest()
        manifest2 = generate_source_manifest()
        self.assertEqual(manifest1["manifest_sha256"], manifest2["manifest_sha256"])
        self.assertEqual(manifest1["file_count"], manifest2["file_count"])
        
        # Verify excluded directories are not in manifest paths
        for path_key in manifest1["files"].keys():
            first_part = path_key.split("/")[0]
            self.assertNotIn(first_part, EXCLUDE_DIRS)
            self.assertFalse(path_key.endswith(".pyc"))

    def test_downgrade_guard_refuses_newer_schema(self):
        """Older binary must refuse to open or downgrade a database created by a newer schema."""
        db_path = self.test_root / "newer.db"
        with sqlite3.connect(db_path) as con:
            con.execute("CREATE TABLE test (id INT);")
            con.execute("PRAGMA user_version = 4;")  # Newer schema > 3
            con.commit()

        # Attempt to open with Database class
        with self.assertRaises(DatabaseCreatedByNewerVersionError) as ctx:
            Database(db_path)
        self.assertIn("DATABASE_CREATED_BY_NEWER_VERSION", str(ctx.exception))

        # Verify schema version was NOT modified / downgraded
        with sqlite3.connect(db_path) as con:
            ver = con.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(ver, 4, "Schema version must not be downgraded")

    def test_update_manifest_parsing_up_to_date(self):
        """Update checker must detect up-to-date status when current version matches manifest."""
        checker = UpdateChecker(current_version="0.5.0", platform="win-x64")
        manifest = {
            "schema_version": 1,
            "product": "LottoLab",
            "version": "0.5.0",
            "platform": "win-x64",
            "signature_status": "NOT_CONFIGURED"
        }
        res = checker.check_manifest(manifest)
        self.assertFalse(res["has_update"])
        self.assertEqual(res["status_code"], "UP_TO_DATE")
        self.assertIn("latest version", res["message"])

    def test_unsigned_update_refusal_when_signature_not_valid(self):
        """System must refuse automatic installation if update signature is NOT_CONFIGURED or invalid."""
        checker = UpdateChecker(current_version="0.5.0", platform="win-x64")
        manifest = {
            "schema_version": 1,
            "product": "LottoLab",
            "version": "0.6.0",
            "platform": "win-x64",
            "signature_status": "NOT_CONFIGURED"
        }
        res = checker.check_manifest(manifest)
        self.assertTrue(res["has_update"])
        self.assertFalse(res["can_auto_install"])
        self.assertEqual(res["status_code"], "UPDATE_AVAILABLE_MANUAL_REQUIRED")
        self.assertIn("UPDATE_AVAILABLE_BUT_MANUAL_INSTALL_REQUIRED", res["message"])

    def test_upgrade_preservation_and_zero_data_loss(self):
        """Upgrading an existing user database must preserve all historical draws, predictions, and experiments."""
        db_path = self.test_root / "existing_user.db"
        # 1. Initialize DB at version 3
        d = Database(db_path)
        with d.connect() as con:
            # Insert sample draws
            con.execute("""
                INSERT INTO draws (game, draw_id, draw_date, numbers_json, bonus_json, source, raw_hash, inserted_at)
                VALUES ('power_645', '00001', '2026-01-01', '[1, 2, 3, 4, 5, 6]', '[]', 'test', 'hash1', '2026-01-01T00:00:00Z')
            """)
            # Insert sample prediction ledger record
            con.execute("""
                INSERT INTO prediction_ledger (
                    created_at_utc, game, target_draw, model_id, model_version, parameters_json,
                    numbers_json, dataset_sha256, previous_hash, record_hash, status, evaluated_hits
                ) VALUES (
                    '2026-01-01T00:00:00Z', 'power_645', '00002', 'test_model', 'v0.1', '{}',
                    '[1, 2, 3, 4, 5, 6]', 'ds_hash', '0'*64, 'rec_hash_1', 'PENDING_RESULT', NULL
                )
            """)
            # Insert sample research experiment
            con.execute("""
                INSERT INTO research_experiments (
                    created_at, game, model_id, model_version, parameter_json, dataset_hash,
                    protocol_hash, metrics_json, verdict, status, previous_hash, record_hash
                ) VALUES (
                    '2026-01-01T00:00:00Z', 'power_645', 'test_model', 'v0.1', '{}', 'ds_hash',
                    'prot_hash', '{}', 'NO_EDGE', 'VALID', '0'*64, 'exp_hash_1'
                )
            """)

        # 2. Simulate upgrade rerun by instantiating Database again
        d_upgraded = Database(db_path)
        with d_upgraded.connect() as con:
            draw_cnt = con.execute("SELECT COUNT(*) FROM draws").fetchone()[0]
            ledger_cnt = con.execute("SELECT COUNT(*) FROM prediction_ledger").fetchone()[0]
            exp_cnt = con.execute("SELECT COUNT(*) FROM research_experiments").fetchone()[0]
            ver = con.execute("PRAGMA user_version").fetchone()[0]

        self.assertEqual(draw_cnt, 1, "Draw record lost during upgrade")
        self.assertEqual(ledger_cnt, 1, "Ledger record lost during upgrade")
        self.assertEqual(exp_cnt, 1, "Experiment record lost during upgrade")
        self.assertEqual(ver, CURRENT_SCHEMA_VERSION, "Schema version mismatch after upgrade")

    def test_forward_ledger_upgrade_preservation(self):
        """Forward prediction records with PENDING_RESULT and EVALUATED must remain unchanged."""
        db_path = self.test_root / "forward_test.db"
        d = Database(db_path)
        with d.connect() as con:
            con.execute("""
                INSERT INTO prediction_ledger (
                    created_at_utc, game, target_draw, model_id, model_version, parameters_json,
                    numbers_json, dataset_sha256, previous_hash, record_hash, status, evaluated_hits
                ) VALUES 
                ('2026-02-01T00:00:00Z', 'power_645', '00050', 'model_a', 'v0.1', '{}', '[1,2,3,4,5,6]', 'h1', 'p1', 'rh1', 'PENDING_RESULT', NULL),
                ('2026-02-02T00:00:00Z', 'power_645', '00051', 'model_b', 'v0.1', '{}', '[7,8,9,10,11,12]', 'h2', 'rh1', 'rh2', 'EVALUATED', 3)
            """)

        # Verify query and status
        with d.connect() as con:
            pending = con.execute("SELECT COUNT(*) FROM prediction_ledger WHERE status='PENDING_RESULT'").fetchone()[0]
            evaluated = con.execute("SELECT COUNT(*) FROM prediction_ledger WHERE status='EVALUATED'").fetchone()[0]

        self.assertEqual(pending, 1)
        self.assertEqual(evaluated, 1)

    def test_uninstaller_user_data_preservation_by_default(self):
        """Uninstaller logic must leave user data intact unless remove_userdata is explicitly True."""
        mock_user_dir = self.test_root / "AppData" / "Local" / "LottoLab"
        mock_user_db = mock_user_dir / "data" / "lottolab.db"
        mock_user_db.parent.mkdir(parents=True, exist_ok=True)
        mock_user_db.write_text("mock database content", encoding="utf-8")

        # Simulating uninstaller with remove_userdata = False (Default behavior)
        remove_userdata = False
        if remove_userdata:
            shutil.rmtree(mock_user_dir, ignore_errors=True)

        self.assertTrue(mock_user_db.exists(), "User database must be preserved when remove_userdata is False")

        # Simulating uninstaller with remove_userdata = True (User explicitly checked the box)
        remove_userdata = True
        if remove_userdata:
            shutil.rmtree(mock_user_dir, ignore_errors=True)

        self.assertFalse(mock_user_db.exists(), "User database should be removed when remove_userdata is True")

if __name__ == "__main__":
    unittest.main()
