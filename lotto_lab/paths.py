"""Paths and Storage Layout Manager for LottoLab.

Supports both Installed Mode (%LOCALAPPDATA%\\LottoLab) and Portable Mode
(via portable.flag in application directory).
Separates application code/binaries from user research data.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional

def get_app_dir() -> Path:
    """Returns directory containing the application binaries or main script."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # Development source tree root
    return Path(__file__).resolve().parent.parent

class AppPaths:
    def __init__(self, override_user_dir: Optional[Path] = None, app_dir: Optional[Path] = None):
        self.app_dir = Path(app_dir).resolve() if app_dir else get_app_dir()
        self.portable_flag_file = self.app_dir / "portable.flag"
        
        if override_user_dir is not None:
            self.user_data_dir = Path(override_user_dir).resolve()
            self.storage_mode = "CUSTOM"
        elif self.portable_flag_file.exists():
            self.user_data_dir = (self.app_dir / "userdata").resolve()
            self.storage_mode = "PORTABLE"
        else:
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                base = Path(local_app_data)
            else:
                base = Path.home() / "AppData" / "Local"
            self.user_data_dir = (base / "LottoLab").resolve()
            self.storage_mode = "INSTALLED"

        self.data_dir = self.user_data_dir / "data"
        self.logs_dir = self.user_data_dir / "logs"
        self.backups_dir = self.user_data_dir / "backups"
        self.reports_dir = self.user_data_dir / "reports"
        self.cache_dir = self.user_data_dir / "cache"
        self.config_dir = self.user_data_dir / "config"

        self.db_path = self.data_dir / "lottolab.db"
        self.config_path = self.config_dir / "config.json"
        self.log_file = self.logs_dir / "lottolab.log"
        self.lock_file = self.user_data_dir / "runtime.lock"

    def ensure_layout(self) -> None:
        """Creates the full directory hierarchy if not already present."""
        for d in [
            self.user_data_dir,
            self.data_dir,
            self.logs_dir,
            self.backups_dir,
            self.reports_dir,
            self.cache_dir,
            self.config_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)

    def to_dict(self) -> Dict[str, str]:
        return {
            "storage_mode": self.storage_mode,
            "app_dir": str(self.app_dir),
            "user_data_dir": str(self.user_data_dir),
            "data_dir": str(self.data_dir),
            "logs_dir": str(self.logs_dir),
            "backups_dir": str(self.backups_dir),
            "reports_dir": str(self.reports_dir),
            "config_dir": str(self.config_dir),
            "db_path": str(self.db_path),
            "lock_file": str(self.lock_file),
        }

# Global singleton initialized on import
PATHS = AppPaths()
