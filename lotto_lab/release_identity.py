"""Release Identity and Deterministic Source Manifest Generator for LottoLab."""
from __future__ import annotations
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Dict, Any

from .version import APP_VERSION, PLATFORM

EXCLUDE_DIRS = {
    ".venv",
    "data",
    "logs",
    "backups",
    "dist",
    "release",
    "__pycache__",
    "release_acceptance",
    "userdata",
    "scratch",
    ".git",
    "build"
}

ALLOWED_EXTENSIONS = {".py", ".md", ".json", ".bat", ".spec"}

def compute_file_sha256(p: Path) -> str:
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest().lower()

def generate_source_manifest(root_dir: Path | None = None) -> Dict[str, Any]:
    """Generates a deterministic inventory of relevant source files."""
    if root_dir is None:
        root_dir = Path(__file__).resolve().parent.parent
    else:
        root_dir = Path(root_dir).resolve()

    files_dict: Dict[str, Dict[str, Any]] = {}

    for dirpath, dirnames, filenames in os.walk(root_dir):
        # In-place prune of excluded directories
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS and not d.startswith(".")]
        rel_dir = Path(dirpath).relative_to(root_dir)
        
        for f in filenames:
            file_path = Path(dirpath) / f
            if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue
            if f.endswith(".pyc") or f == ".write_test":
                continue
            
            rel_path = str((rel_dir / f).as_posix())
            # Skip generated manifest inside build or evaluation results if dynamic
            if rel_path.startswith("build/") or rel_path.startswith("userdata/"):
                continue

            size = file_path.stat().st_size
            sha = compute_file_sha256(file_path)
            files_dict[rel_path] = {
                "size_bytes": size,
                "sha256": sha
            }

    # Deterministic JSON canonical string
    canonical = json.dumps(files_dict, sort_keys=True, separators=(",", ":"))
    manifest_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest().lower()

    return {
        "app_name": "LottoLab",
        "version": APP_VERSION,
        "platform": PLATFORM,
        "file_count": len(files_dict),
        "manifest_sha256": manifest_sha256,
        "files": dict(sorted(files_dict.items()))
    }

def save_source_manifest(root_dir: Path | None = None, out_path: Path | None = None) -> Path:
    if root_dir is None:
        root_dir = Path(__file__).resolve().parent.parent
    else:
        root_dir = Path(root_dir).resolve()
    
    if out_path is None:
        out_path = root_dir / "build" / "source-manifest.json"
    else:
        out_path = Path(out_path).resolve()

    manifest = generate_source_manifest(root_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return out_path

def get_release_id(app_dir: Path | None = None) -> str:
    """Returns unique release identity string for this build."""
    if app_dir is None:
        if getattr(sys, "frozen", False):
            app_dir = Path(sys.executable).resolve().parent
        else:
            app_dir = Path(__file__).resolve().parent.parent

    # Try to load existing source-manifest.json
    candidates = [
        app_dir / "build" / "source-manifest.json",
        app_dir / "_internal" / "build" / "source-manifest.json",
        app_dir / "source-manifest.json"
    ]
    for c in candidates:
        if c.exists():
            try:
                data = json.loads(c.read_text(encoding="utf-8"))
                short_hash = data.get("manifest_sha256", "")[:8]
                if short_hash:
                    return f"{APP_VERSION}-{PLATFORM}-{short_hash}"
            except Exception:
                pass

    # If running live in source tree, compute manifest hash
    try:
        manifest = generate_source_manifest(app_dir)
        short_hash = manifest["manifest_sha256"][:8]
        return f"{APP_VERSION}-{PLATFORM}-{short_hash}"
    except Exception:
        return f"{APP_VERSION}-{PLATFORM}-dev"
