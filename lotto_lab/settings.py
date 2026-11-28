"""Atomic Configuration System for LottoLab.

Persists user settings in JSON format inside the config directory.
Includes atomic write safeguards and corruption recovery.
"""
from __future__ import annotations
import json
import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

from .paths import PATHS

logger = logging.getLogger(__name__)

DEFAULT_CONFIG: Dict[str, Any] = {
    "schema": 1,
    "theme": "clam",
    "default_game": "power_655",
    "monte_carlo_default": 1000,
    "last_geometry": "1300x820",
    "backup_retention": {
        "daily": 14,
        "pre_update": 5,
        "pre_migration": 5
    },
    "single_instance_enforced": True
}

class SettingsManager:
    def __init__(self, config_path: Optional[Path] = None, config_dir: Optional[Path] = None):
        if config_dir is not None:
            self.config_path = Path(config_dir) / "config.json"
        else:
            self.config_path = config_path or PATHS.config_path
        self._data: Dict[str, Any] = {}
        self.load()

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def load(self) -> Dict[str, Any]:
        """Loads configuration from disk, recovering if corrupted."""
        PATHS.ensure_layout()
        if not self.config_path.exists():
            self._data = dict(DEFAULT_CONFIG)
            self.save()
            return self._data

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                content = json.load(f)
            if not isinstance(content, dict):
                raise ValueError("Config JSON root must be an object")
            # Merge defaults for any missing keys
            merged = dict(DEFAULT_CONFIG)
            merged.update(content)
            self._data = merged
            return self._data
        except Exception as e:
            logger.warning(f"Malformed or corrupt config file detected: {e}. Recovering defaults.")
            self._recover_corrupted()
            return self._data

    def save(self) -> Path:
        """Atomically saves settings to disk via temporary file."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.config_path.with_suffix(".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            # Atomic replace
            os.replace(tmp_path, self.config_path)
            return self.config_path
        except Exception as e:
            logger.error(f"Failed to atomically write config to {self.config_path}: {e}")
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            raise

    def _recover_corrupted(self) -> None:
        """Backs up corrupted config file and writes fresh defaults."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        corrupt_backup = self.config_path.with_name(f"config_corrupt_{ts}.json")
        try:
            if self.config_path.exists():
                shutil.copy2(self.config_path, corrupt_backup)
        except Exception as copy_err:
            logger.warning(f"Could not copy corrupt config: {copy_err}")

        self._data = dict(DEFAULT_CONFIG)
        self.save()

SETTINGS = SettingsManager()
