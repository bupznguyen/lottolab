"""Tests for Phase 4 Windows Release Hardening components.

Tests:
1. AppPaths installed vs portable modes.
2. SettingsManager atomic write, read, corrupted config recovery.
3. BackupManager SQLite online backup, verification, retention, safe restore.
4. AppLifecycleManager single instance locking, crash detection, diagnostics export.
5. Research Core freeze hash integrity against manifest.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from lotto_lab.paths import AppPaths
from lotto_lab.settings import SettingsManager
from lotto_lab.backup_manager import BackupManager
from lotto_lab.app_lifecycle import AppLifecycleManager
from lotto_lab.version import APP_VERSION, BUILD_CHANNEL

class TestReleaseHardening(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="lottolab_test_hardening_"))

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_paths_layout_installed_mode(self):
        app_dir = self.tmp_dir / "app"
        app_dir.mkdir()
        # Without portable.flag
        paths = AppPaths(app_dir=app_dir)
        self.assertEqual(paths.storage_mode, "INSTALLED")
        paths.ensure_layout()
        self.assertTrue(paths.user_data_dir.exists())
        self.assertTrue(paths.data_dir.exists())
        self.assertTrue(paths.backups_dir.exists())
        self.assertTrue(paths.logs_dir.exists())
        self.assertTrue(paths.reports_dir.exists())
        self.assertTrue(paths.config_dir.exists())

    def test_paths_layout_portable_mode(self):
        app_dir = self.tmp_dir / "app_portable"
        app_dir.mkdir()
        (app_dir / "portable.flag").touch()
        paths = AppPaths(app_dir=app_dir)
        self.assertEqual(paths.storage_mode, "PORTABLE")
        self.assertEqual(paths.user_data_dir.resolve(), (app_dir / "userdata").resolve())
        paths.ensure_layout()
        self.assertTrue((app_dir / "userdata" / "data").exists())

    def test_settings_manager_atomic_and_recovery(self):
        cfg_dir = self.tmp_dir / "config"
        mgr = SettingsManager(config_dir=cfg_dir)
        self.assertEqual(mgr.get("default_game"), "power_655")
        
        # Modify and save
        mgr.set("window_geometry", "1400x900")
        mgr.set("auto_backup_on_startup", False)
        saved_path = mgr.save()
        self.assertTrue(saved_path.exists())

        # Reload
        mgr2 = SettingsManager(config_dir=cfg_dir)
        self.assertEqual(mgr2.get("window_geometry"), "1400x900")
        self.assertEqual(mgr2.get("auto_backup_on_startup"), False)

        # Corrupted config recovery
        cfg_file = cfg_dir / "config.json"
        cfg_file.write_text("{bad json: true", encoding="utf-8")
        mgr_corrupt = SettingsManager(config_dir=cfg_dir)
        self.assertEqual(mgr_corrupt.get("default_game"), "power_655") # Recovered to default
        self.assertTrue(cfg_file.exists()) # Re-saved valid default

    def _create_sample_db(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(db_path)
        with con:
            con.execute("PRAGMA user_version = 3")
            con.execute("CREATE TABLE draws (id INT PRIMARY KEY, date TEXT)")
            con.execute("INSERT INTO draws VALUES (1, '2026-10-01'), (2, '2026-10-02')")
            con.execute("CREATE TABLE predictions (id INT PRIMARY KEY, val TEXT)")
            con.execute("CREATE TABLE backtests (id INT PRIMARY KEY)")
            con.execute("CREATE TABLE prediction_ledger (id INT PRIMARY KEY)")
            con.execute("CREATE TABLE research_experiments (id INT PRIMARY KEY)")
        con.close()

    def test_backup_manager_workflow(self):
        db_path = self.tmp_dir / "data" / "lottolab.db"
        baks_dir = self.tmp_dir / "backups"
        self._create_sample_db(db_path)

        mgr = BackupManager(db_path=db_path, backups_dir=baks_dir)
        meta = mgr.create_backup(backup_type="manual", note="Test backup")
        
        bak_file = Path(meta["backup_file"])
        self.assertTrue(bak_file.exists())
        self.assertTrue((baks_dir / f"{bak_file.name}.sha256").exists())
        self.assertTrue((baks_dir / f"{bak_file.stem}.json").exists())

        # Verify backup
        ver_res = mgr.verify_backup(bak_file)
        self.assertTrue(ver_res["valid"], f"Verification failed: {ver_res.get('error')}")

        # List backups
        baks = mgr.list_backups()
        self.assertEqual(len(baks), 1)
        self.assertEqual(baks[0]["backup_type"], "manual")
        self.assertEqual(baks[0]["row_counts"]["draws"], 2)

        # Safe Restore test
        # 1. Modify active db
        con = sqlite3.connect(db_path)
        with con:
            con.execute("INSERT INTO draws VALUES (3, '2026-10-03')")
        con.close()
        
        # 2. Restore from backup
        restore_res = mgr.restore_backup(bak_file)
        self.assertEqual(restore_res["status"], "RESTORE_SUCCESS")
        
        # Verify active db has 2 draws restored
        con = sqlite3.connect(db_path)
        cnt = con.execute("SELECT COUNT(*) FROM draws").fetchone()[0]
        con.close()
        self.assertEqual(cnt, 2)

    def test_app_lifecycle_locking_and_crash_detection(self):
        app_dir = self.tmp_dir / "app"
        app_dir.mkdir()
        (app_dir / "portable.flag").touch()
        paths = AppPaths(app_dir=app_dir)
        paths.ensure_layout()
        self._create_sample_db(paths.db_path)

        lc = AppLifecycleManager(paths=paths)
        acquired, is_stale = lc.acquire_lock()
        self.assertTrue(acquired)
        self.assertFalse(is_stale)

        # Second acquisition with same PID should succeed (reentrant in same process)
        acquired2, _ = lc.acquire_lock()
        self.assertTrue(acquired2)

        # Clean release
        lc.release_lock()
        self.assertFalse(paths.lock_file.exists())

        # Simulate crashed / dead process PID
        # PID 99999999 is invalid on Windows
        paths.lock_file.write_text(json.dumps({"pid": 99999999, "created_at": "test"}), encoding="utf-8")
        acquired3, is_stale3 = lc.acquire_lock()
        self.assertTrue(acquired3)
        self.assertTrue(is_stale3)
        lc.release_lock()

    def test_diagnostics_export(self):
        app_dir = self.tmp_dir / "app"
        app_dir.mkdir()
        (app_dir / "portable.flag").touch()
        paths = AppPaths(app_dir=app_dir)
        paths.ensure_layout()
        self._create_sample_db(paths.db_path)
        (paths.logs_dir / "lottolab.log").write_text("2026-10-08 INFO Test log line", encoding="utf-8")

        lc = AppLifecycleManager(paths=paths)
        diag_zip = lc.export_diagnostics_bundle()
        self.assertTrue(diag_zip.exists())
        self.assertTrue(diag_zip.stat().st_size > 0)

    def test_research_core_manifest_freeze_hashes(self):
        # Verify research manifest against actual core files in workspace
        root = Path(__file__).resolve().parent.parent
        manifest_path = root / "release" / "research_core_manifest.json"
        self.assertTrue(manifest_path.exists(), "Manifest file missing")

        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        for rel, item in manifest["files"].items():
            expected = item["sha256"]
            fpath = root / rel
            self.assertTrue(fpath.exists(), f"Missing file in manifest {rel}")
            actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
            self.assertEqual(actual, expected, f"Research file hash modified: {rel}")

if __name__ == "__main__":
    unittest.main()
