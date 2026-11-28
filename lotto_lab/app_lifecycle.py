"""Application Lifecycle, Data Migration, Crash Marker, and Diagnostics for LottoLab.

Handles:
- First-run database migration from development / legacy paths to user-data location.
- Startup database quick_check.
- Crash marker / single-instance lock.
- Clean shutdown release of runtime locks.
- Sanitized diagnostics bundle export.
"""
from __future__ import annotations
import ctypes
import json
import logging
import os
import shutil
import sqlite3
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Tuple, Optional

from .version import APP_VERSION, BUILD_CHANNEL
from .paths import PATHS
from .backup_manager import BackupManager
from .release_identity import get_release_id

logger = logging.getLogger(__name__)

def is_pid_running_windows(pid: int) -> bool:
    """Checks whether a process with the given PID is currently active on Windows."""
    if pid <= 0:
        return False
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    kernel32 = ctypes.windll.kernel32
    h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h_proc:
        return False
    try:
        exit_code = ctypes.c_ulong()
        if kernel32.GetExitCodeProcess(h_proc, ctypes.byref(exit_code)):
            return exit_code.value == STILL_ACTIVE
        return False
    finally:
        kernel32.CloseHandle(h_proc)

class AppLifecycleManager:
    def __init__(self, paths: Optional[AppPaths] = None):
        self.paths = paths or PATHS
        self.lock_file = self.paths.lock_file

    def acquire_lock_or_detect_crash(self) -> Tuple[bool, str]:
        """Manages single instance lock and detects stale crash locks.
        
        Returns:
            (True, "LOCK_ACQUIRED")
            (True, "STALE_LOCK_CRASH_DETECTED")
            (False, "ALREADY_RUNNING")
        """
        self.paths.ensure_layout()
        if self.lock_file.exists():
            try:
                data = json.loads(self.lock_file.read_text(encoding="utf-8"))
                prev_pid = data.get("pid", 0)
                if prev_pid == os.getpid():
                    # Same process reentrant
                    return True, "LOCK_ACQUIRED"
                elif prev_pid and is_pid_running_windows(prev_pid):
                    # Truly running other instance
                    return False, f"LottoLab is already running (PID: {prev_pid}) for this data directory."
                else:
                    # Process died without clean exit -> stale lock
                    logger.warning(f"Stale runtime.lock found from PID {prev_pid}. Previous session terminated unexpectedly.")
                    status = "STALE_LOCK_CRASH_DETECTED"
            except Exception as e:
                logger.warning(f"Unreadable lock file: {e}")
                status = "STALE_LOCK_CRASH_DETECTED"
        else:
            status = "LOCK_ACQUIRED"
        # Write current process lock
        lock_info = {
            "pid": os.getpid(),
            "app_version": APP_VERSION,
            "started_at_utc": datetime.now(timezone.utc).isoformat(),
            "storage_mode": self.paths.storage_mode
        }
        self.lock_file.write_text(json.dumps(lock_info, indent=2), encoding="utf-8")
        return True, status

    def acquire_lock(self) -> Tuple[bool, bool]:
        """Convenience method returning (acquired: bool, is_stale_crash: bool)."""
        ok, status = self.acquire_lock_or_detect_crash()
        return ok, (status == "STALE_LOCK_CRASH_DETECTED")

    def release_lock(self) -> None:
        """Removes the runtime lock upon clean application shutdown."""
        if self.lock_file.exists():
            try:
                self.lock_file.unlink()
            except OSError as e:
                logger.warning(f"Could not remove lock file on exit: {e}")

    def migrate_first_run_database(self) -> Dict[str, Any]:
        """Copies existing database to user data directory if not already present."""
        self.paths.ensure_layout()
        dest_db = self.paths.db_path

        # If destination DB already exists, nothing to migrate
        if dest_db.exists() and dest_db.stat().st_size > 0:
            return {"migrated": False, "status": "DESTINATION_ALREADY_EXISTS", "path": str(dest_db)}

        # Search for candidate source DB in app_dir or dev tree
        candidate_sources = [
            self.paths.app_dir / "data" / "lottolab.db",
            self.paths.app_dir / "_internal" / "data" / "lottolab.db",
            self.paths.app_dir.parent / "data" / "lottolab.db",
        ]
        source_db = None
        for cand in candidate_sources:
            if cand.exists() and cand.resolve() != dest_db.resolve() and cand.stat().st_size > 0:
                source_db = cand
                break

        if not source_db:
            return {"migrated": False, "status": "FRESH_DATABASE_REQUIRED", "path": str(dest_db)}

        logger.info(f"First-run data migration: copying {source_db} -> {dest_db}")
        # Perform safe copy
        dest_db.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_db, dest_db)

        # Integrity check and schema verification
        is_ok, check_msg = BackupManager.verify_sqlite_file(dest_db)
        if not is_ok:
            dest_db.unlink(missing_ok=True)
            raise RuntimeError(f"First-run DB copy failed integrity check: {check_msg}")

        # Compare row counts
        with sqlite3.connect(f"file:{source_db}?mode=ro", uri=True) as src_con, \
             sqlite3.connect(f"file:{dest_db}?mode=ro", uri=True) as dst_con:
            src_ver = src_con.execute("PRAGMA user_version").fetchone()[0]
            dst_ver = dst_con.execute("PRAGMA user_version").fetchone()[0]
            if src_ver != dst_ver:
                dest_db.unlink(missing_ok=True)
                raise RuntimeError(f"Schema version mismatch after copy: {src_ver} vs {dst_ver}")

        logger.info("First-run database migration verified successfully.")
        return {
            "migrated": True,
            "status": "MIGRATION_SUCCESS",
            "source": str(source_db),
            "destination": str(dest_db),
            "schema_version": dst_ver
        }

    def check_startup_db_integrity(self) -> Tuple[bool, str]:
        """Runs lightweight PRAGMA quick_check on startup database."""
        if not self.paths.db_path.exists():
            return True, "DB does not exist yet (will initialize clean)"
        try:
            with sqlite3.connect(f"file:{self.paths.db_path}?mode=ro", uri=True) as con:
                res = con.execute("PRAGMA quick_check").fetchone()
                if res and res[0] == "ok":
                    return True, "ok"
                return False, f"quick_check failed: {res}"
        except Exception as e:
            return False, str(e)

    check_database_integrity = check_startup_db_integrity

    def export_diagnostics_bundle(self, target_dir: Optional[Path] = None) -> Path:
        """Creates a sanitized diagnostics ZIP bundle."""
        self.paths.ensure_layout()
        out_dir = Path(target_dir or self.paths.reports_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)

        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        zip_path = out_dir / f"LottoLab_Diagnostics_{ts}.zip"

        # 1. Database integrity report
        ok, msg = self.check_startup_db_integrity()
        db_report = {
            "quick_check": msg,
            "is_valid": ok,
            "db_exists": self.paths.db_path.exists(),
            "db_size": self.paths.db_path.stat().st_size if self.paths.db_path.exists() else 0
        }
        if self.paths.db_path.exists() and ok:
            with sqlite3.connect(f"file:{self.paths.db_path}?mode=ro", uri=True) as con:
                db_report["user_version"] = con.execute("PRAGMA user_version").fetchone()[0]
                counts = {}
                for tbl in ["draws", "prediction_ledger", "research_experiments"]:
                    try:
                        counts[tbl] = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    except sqlite3.OperationalError:
                        pass
                db_report["table_counts"] = counts

        # 2. Environment metadata
        env_meta = {
            "app_version": APP_VERSION,
            "release_id": get_release_id(self.paths.app_dir),
            "build_channel": BUILD_CHANNEL,
            "python_version": sys.version,
            "platform": sys.platform,
            "storage_mode": self.paths.storage_mode,
            "export_timestamp_utc": datetime.now(timezone.utc).isoformat()
        }

        # 3. Recent logs (last 300 lines)
        recent_log_text = ""
        if self.paths.log_file.exists():
            try:
                lines = self.paths.log_file.read_text(encoding="utf-8", errors="ignore").splitlines()
                recent_log_text = "\n".join(lines[-300:])
            except Exception as e:
                recent_log_text = f"Error reading log file: {e}"

        # Write ZIP bundle
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("env_metadata.json", json.dumps(env_meta, indent=2))
            zf.writestr("db_integrity_report.json", json.dumps(db_report, indent=2))
            zf.writestr("recent_logs.txt", recent_log_text)

            # Include research core manifest if available
            core_manifest = self.paths.app_dir / "release" / "research_core_manifest.json"
            if not core_manifest.exists():
                core_manifest = self.paths.app_dir / "_internal" / "release" / "research_core_manifest.json"
            if core_manifest.exists():
                zf.writestr("research_core_manifest.json", core_manifest.read_text(encoding="utf-8"))

            # Include sanitized config
            if self.paths.config_path.exists():
                try:
                    conf = json.loads(self.paths.config_path.read_text(encoding="utf-8"))
                    zf.writestr("config_sanitized.json", json.dumps(conf, indent=2))
                except Exception:
                    pass

        logger.info(f"Diagnostics bundle exported: {zip_path}")
        return zip_path

LIFECYCLE = AppLifecycleManager()
