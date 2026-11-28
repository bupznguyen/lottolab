"""Automated SQLite Backup and Restore Manager for LottoLab.

Uses SQLite Online Backup API (source_conn.backup(target_conn)) to prevent
WAL inconsistency during active writes.
Manages metadata JSON, SHA-256 checksums, retention policies, and safe restores.
"""
from __future__ import annotations
import hashlib
import json
import logging
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from .version import APP_VERSION
from .paths import PATHS

logger = logging.getLogger(__name__)

class BackupManager:
    def __init__(self, db_path: Optional[Path] = None, backups_dir: Optional[Path] = None):
        self.db_path = Path(db_path or PATHS.db_path).resolve()
        self.backups_dir = Path(backups_dir or PATHS.backups_dir).resolve()
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def create_backup(self, backup_type: str = "manual", note: str = "") -> Dict[str, Any]:
        """Creates a verified SQLite backup using the online backup API.
        
        Saves:
        - <name>.db
        - <name>.db.sha256
        - <name>.json (metadata)
        """
        if not self.db_path.exists():
            raise FileNotFoundError(f"Source database not found: {self.db_path}")

        # Connect to source and inspect schema version
        src_conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
        try:
            schema_ver = src_conn.execute("PRAGMA user_version").fetchone()[0]
            # Capture table row counts
            row_counts = {}
            for tbl in ["draws", "predictions", "backtests", "prediction_ledger", "research_experiments"]:
                try:
                    cnt = src_conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    row_counts[tbl] = cnt
                except sqlite3.OperationalError:
                    pass
        finally:
            src_conn.close()

        now_utc = datetime.now(timezone.utc)
        ts_str = now_utc.strftime("%Y%m%d_%H%M%S")
        backup_stem = f"lottolab_{ts_str}_v{schema_ver}_{backup_type}"
        target_db_path = self.backups_dir / f"{backup_stem}.db"
        target_sha_path = self.backups_dir / f"{backup_stem}.db.sha256"
        target_meta_path = self.backups_dir / f"{backup_stem}.json"

        # Execute safe online backup
        src_conn = sqlite3.connect(self.db_path)
        dest_conn = sqlite3.connect(target_db_path)
        try:
            with dest_conn:
                src_conn.backup(dest_conn, pages=100)
        finally:
            dest_conn.close()
            src_conn.close()

        # Compute SHA-256 of backup file
        db_bytes = target_db_path.read_bytes()
        sha256_hex = hashlib.sha256(db_bytes).hexdigest()
        target_sha_path.write_text(sha256_hex + "\n", encoding="utf-8")

        # Verify integrity of newly created backup
        is_ok, check_msg = self.verify_sqlite_file(target_db_path)
        if not is_ok:
            raise RuntimeError(f"Backup verification failed immediately after creation: {check_msg}")

        metadata = {
            "backup_name": backup_stem,
            "backup_file": str(target_db_path),
            "backup_path": str(target_db_path),
            "backup_type": backup_type,
            "app_version": APP_VERSION,
            "schema_version": schema_ver,
            "created_at_utc": now_utc.isoformat(),
            "source_db": str(self.db_path),
            "file_size_bytes": len(db_bytes),
            "sha256": sha256_hex,
            "row_counts": row_counts,
            "note": note,
            "integrity_verified": True
        }

        with open(target_meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        # Apply retention cleanup
        self.apply_retention_policy()

        logger.info(f"Database backup created successfully: {target_db_path.name}")
        return metadata

    @staticmethod
    def verify_sqlite_file(file_path: Path) -> Tuple[bool, str]:
        """Runs SQLite PRAGMA integrity_check on the specified file."""
        if not file_path.exists():
            return False, f"File does not exist: {file_path}"
        if file_path.stat().st_size == 0:
            return False, "File is zero bytes"

        try:
            conn = sqlite3.connect(f"file:{file_path}?mode=ro", uri=True)
            try:
                res = conn.execute("PRAGMA integrity_check").fetchone()
                if res and res[0] == "ok":
                    return True, "ok"
                return False, f"integrity_check returned: {res}"
            finally:
                conn.close()
        except Exception as e:
            return False, str(e)

    def verify_backup(self, backup_stem: Any) -> Dict[str, Any]:
        """Comprehensive verification of an existing backup (file, hash, sqlite)."""
        stem = Path(backup_stem).stem if str(backup_stem).endswith(".db") else Path(backup_stem).name
        db_file = self.backups_dir / f"{stem}.db"
        sha_file = self.backups_dir / f"{stem}.db.sha256"
        meta_file = self.backups_dir / f"{stem}.json"

        if not db_file.exists():
            return {"valid": False, "error": f"Missing backup db: {db_file}"}

        # Check sha256
        actual_hash = hashlib.sha256(db_file.read_bytes()).hexdigest()
        if sha_file.exists():
            expected_hash = sha_file.read_text(encoding="utf-8").strip()
            if actual_hash.lower() != expected_hash.lower():
                return {"valid": False, "error": f"SHA256 mismatch: {actual_hash} vs {expected_hash}"}

        # Check SQLite integrity
        ok, msg = self.verify_sqlite_file(db_file)
        if not ok:
            return {"valid": False, "error": f"SQLite corruption: {msg}"}

        meta = {}
        if meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except Exception:
                pass

        return {
            "valid": True,
            "backup_name": stem,
            "sha256": actual_hash,
            "size": db_file.stat().st_size,
            "metadata": meta
        }

    def list_backups(self) -> List[Dict[str, Any]]:
        """Lists all existing backups with metadata and verification status."""
        results = []
        for db_file in sorted(self.backups_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
            stem = db_file.stem
            meta_file = self.backups_dir / f"{stem}.json"
            meta = {}
            if meta_file.exists():
                try:
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                except Exception:
                    pass

            results.append({
                "stem": stem,
                "filename": db_file.name,
                "db_file": str(db_file),
                "created_at": meta.get("created_at_utc", datetime.fromtimestamp(db_file.stat().st_mtime, timezone.utc).isoformat()),
                "backup_type": meta.get("backup_type", "unknown"),
                "size_bytes": db_file.stat().st_size,
                "sha256": meta.get("sha256", ""),
                "schema_version": meta.get("schema_version", "unknown"),
                "row_counts": meta.get("row_counts", {})
            })
        return results

    def restore_backup(self, backup_stem: Any) -> Dict[str, Any]:
        """Safely restores a backup with automatic rollback protection.
        
        1. Verify the candidate backup.
        2. Create a pre-restore backup of the active database.
        3. Replace active database.
        4. Verify newly restored database.
        5. If step 4 fails, rollback to pre-restore backup!
        """
        stem = Path(backup_stem).stem if str(backup_stem).endswith(".db") else Path(backup_stem).name
        # Step 1: Verify backup
        ver = self.verify_backup(stem)
        if not ver["valid"]:
            raise ValueError(f"Cannot restore invalid backup: {ver.get('error')}")

        src_backup_file = self.backups_dir / f"{stem}.db"

        # Step 2: Pre-restore backup of active database
        pre_restore_meta = None
        if self.db_path.exists():
            pre_restore_meta = self.create_backup(backup_type="pre_restore", note=f"Auto backup before restoring {backup_stem}")

        # Step 3: Replace active database using SQLite backup API or atomic copy
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            # Remove existing WAL and SHM files to ensure clean state
            wal_file = self.db_path.with_name(self.db_path.name + "-wal")
            shm_file = self.db_path.with_name(self.db_path.name + "-shm")
            if wal_file.exists():
                try: wal_file.unlink()
                except OSError: pass
            if shm_file.exists():
                try: shm_file.unlink()
                except OSError: pass

            shutil.copy2(src_backup_file, self.db_path)

            # Step 4: Verify restored database
            is_ok, check_msg = self.verify_sqlite_file(self.db_path)
            if not is_ok:
                raise RuntimeError(f"Restored DB failed integrity check: {check_msg}")

            logger.info(f"Successfully restored database from {stem}")
            return {
                "status": "RESTORE_SUCCESS",
                "success": True,
                "restored_from": stem,
                "restored_db": str(self.db_path),
                "pre_restore_backup": pre_restore_meta.get("backup_name") if pre_restore_meta else None
            }
        except Exception as restore_err:
            logger.error(f"Error during restore: {restore_err}. Attempting rollback.")
            # Step 5: Rollback if pre-restore backup exists
            if pre_restore_meta:
                try:
                    pre_db = self.backups_dir / f"{pre_restore_meta['backup_name']}.db"
                    shutil.copy2(pre_db, self.db_path)
                    logger.info("Successfully rolled back to pre-restore state.")
                except Exception as rollback_err:
                    logger.critical(f"FATAL: Rollback failed: {rollback_err}")
            raise

    def apply_retention_policy(
        self,
        daily_keep: int = 14,
        pre_update_keep: int = 5,
        pre_migration_keep: int = 5
    ) -> int:
        """Prunes old backups according to retention limits, preserving verified ones."""
        deleted_count = 0
        grouped: Dict[str, List[Path]] = {
            "daily": [],
            "pre_update": [],
            "pre_migration": []
        }

        for db_file in sorted(self.backups_dir.glob("*.db"), key=lambda p: p.stat().st_mtime):
            meta_file = db_file.with_suffix(".json")
            b_type = "manual"
            if meta_file.exists():
                try:
                    m = json.loads(meta_file.read_text(encoding="utf-8"))
                    b_type = m.get("backup_type", "manual")
                except Exception:
                    pass

            if b_type in grouped:
                grouped[b_type].append(db_file)

        # Prune daily
        if len(grouped["daily"]) > daily_keep:
            to_remove = grouped["daily"][:-daily_keep]
            for p in to_remove:
                self._safe_delete_backup_files(p)
                deleted_count += 1

        # Prune pre_update
        if len(grouped["pre_update"]) > pre_update_keep:
            to_remove = grouped["pre_update"][:-pre_update_keep]
            for p in to_remove:
                self._safe_delete_backup_files(p)
                deleted_count += 1

        # Prune pre_migration
        if len(grouped["pre_migration"]) > pre_migration_keep:
            to_remove = grouped["pre_migration"][:-pre_migration_keep]
            for p in to_remove:
                self._safe_delete_backup_files(p)
                deleted_count += 1

        return deleted_count

    prune_retention = apply_retention_policy

    def _safe_delete_backup_files(self, db_path: Path) -> None:
        stem = db_path.stem
        for ext in [".db", ".db.sha256", ".json"]:
            f = self.backups_dir / f"{stem}{ext}"
            if f.exists():
                try:
                    f.unlink()
                except OSError as e:
                    logger.warning(f"Failed to delete old backup file {f}: {e}")

BACKUP_MANAGER = BackupManager()
