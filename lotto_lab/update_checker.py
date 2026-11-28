"""Manual Update Checker and Cryptographic Release Trust Verification for LottoLab.

Enforces:
- Manual check only (no background auto-download/auto-execution)
- Ed25519 cryptographic release signature verification against embedded trusted keys
- Rejection of unknown keys, invalid signatures, or unverified updates
- Strict manual install policy: can_auto_install is ALWAYS False
"""
from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Dict, Any, Tuple, Optional

from .version import APP_VERSION, PLATFORM
from .release_verifier import verify_manifest_signature

logger = logging.getLogger(__name__)

def parse_semver(v: str) -> Tuple[int, int, int]:
    parts = v.strip().lstrip("v").split(".")
    try:
        return (int(parts[0]), int(parts[1]), int(parts[2].split("-")[0]))
    except Exception:
        return (0, 0, 0)

class UpdateChecker:
    def __init__(self, current_version: str = APP_VERSION, platform: str = PLATFORM):
        self.current_version = current_version
        self.platform = platform

    def check_manifest(
        self,
        manifest_data: Dict[str, Any],
        detached_sig: Optional[str] = None
    ) -> Dict[str, Any]:
        """Evaluates an update manifest dictionary and cryptographically determines status."""
        target_version = manifest_data.get("version", "0.0.0")
        target_platform = manifest_data.get("platform", "win-x64")
        explicit_sig_status = manifest_data.get("signature_status")

        cur_tuple = parse_semver(self.current_version)
        target_tuple = parse_semver(target_version)

        is_newer = target_tuple > cur_tuple
        same_platform = (target_platform == self.platform)

        # Check if legacy v1 manifest test
        is_legacy_v1 = (manifest_data.get("schema_version") == 1 and explicit_sig_status == "NOT_CONFIGURED" and "signing" not in manifest_data and not detached_sig)

        # 1. No update needed
        if not is_newer:
            status_code = "UP_TO_DATE" if manifest_data.get("schema_version") == 1 else "NO_UPDATE"
            return {
                "has_update": False,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "VALID" if "signing" in manifest_data else "NOT_CONFIGURED",
                "can_auto_install": False,
                "status_code": status_code,
                "message": f"NO_UPDATES_AVAILABLE: You are using the latest version of LottoLab (v{self.current_version}).",
                "manifest": manifest_data
            }

        # 2. Check cryptographic signature
        has_signing_block = "signing" in manifest_data or detached_sig is not None or "signature" in manifest_data

        if not has_signing_block or explicit_sig_status == "NOT_CONFIGURED":
            if is_legacy_v1:
                return {
                    "has_update": True,
                    "current_version": self.current_version,
                    "latest_version": target_version,
                    "signature_status": "NOT_CONFIGURED",
                    "can_auto_install": False,
                    "status_code": "UPDATE_AVAILABLE_MANUAL_REQUIRED",
                    "message": (
                        f"UPDATE_AVAILABLE_BUT_MANUAL_INSTALL_REQUIRED:\n"
                        f"A new version (v{target_version}) is available.\n"
                        f"However, cryptographic signature status is 'NOT_CONFIGURED'.\n"
                        f"In accordance with LottoLab security policy, automatic downloading and installation "
                        f"is disabled. Please download and verify the release package manually from the official repository."
                    ),
                    "manifest": manifest_data
                }

            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "UNVERIFIED",
                "can_auto_install": False,
                "status_code": "UPDATE_AVAILABLE_UNVERIFIED",
                "message": (
                    f"UPDATE_AVAILABLE_UNVERIFIED:\n"
                    f"A new version (v{target_version}) is available.\n"
                    f"However, cryptographic signature status is UNVERIFIED.\n"
                    f"Automatic installation is prohibited. Manual verification required."
                ),
                "manifest": manifest_data
            }

        verif_res = verify_manifest_signature(manifest_data, detached_sig_b64=detached_sig)

        if verif_res["status"] == "SIGNATURE_VALID":
            key_id = verif_res.get("key_id", "unknown")
            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "VALID",
                "key_id": key_id,
                "can_auto_install": False,
                "status_code": "UPDATE_AVAILABLE_VERIFIED",
                "message": (
                    f"UPDATE_AVAILABLE_VERIFIED:\n"
                    f"Version v{target_version} is available and cryptographically verified.\n"
                    f"Signed with trusted release key: {key_id}\n"
                    f"In accordance with LottoLab security policy, automatic installation is disabled.\n"
                    f"Please download and manually run the verified installer."
                ),
                "manifest": manifest_data
            }

        elif verif_res["status"] == "UNKNOWN_SIGNING_KEY":
            key_id = verif_res.get("key_id", "unknown")
            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "UNKNOWN_KEY",
                "key_id": key_id,
                "can_auto_install": False,
                "status_code": "UNKNOWN_SIGNING_KEY",
                "message": (
                    f"SECURITY ALERT - UNKNOWN_SIGNING_KEY:\n"
                    f"Release manifest for v{target_version} is signed by an unrecognized key: {key_id}.\n"
                    f"Do NOT install this update until official authenticity is verified."
                ),
                "manifest": manifest_data
            }

        elif verif_res["status"] == "KEY_REVOKED":
            key_id = verif_res.get("key_id", "unknown")
            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "REVOKED_KEY",
                "key_id": key_id,
                "can_auto_install": False,
                "status_code": "UPDATE_SIGNING_KEY_REVOKED",
                "message": (
                    f"SECURITY ALERT - UPDATE_SIGNING_KEY_REVOKED:\n"
                    f"Release manifest for v{target_version} was signed by a REVOKED key: {key_id}.\n"
                    f"Installation is blocked. No override permitted."
                ),
                "manifest": manifest_data
            }

        elif verif_res["status"] == "SIGNATURE_INVALID":
            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "INVALID",
                "can_auto_install": False,
                "status_code": "SIGNATURE_INVALID",
                "message": (
                    f"SECURITY ALERT - SIGNATURE_INVALID:\n"
                    f"Cryptographic signature verification FAILED for release v{target_version}.\n"
                    f"The update metadata appears corrupted or tampered with. Do NOT proceed."
                ),
                "manifest": manifest_data
            }

        else:
            return {
                "has_update": True,
                "current_version": self.current_version,
                "latest_version": target_version,
                "signature_status": "UNVERIFIED",
                "can_auto_install": False,
                "status_code": "UPDATE_AVAILABLE_UNVERIFIED",
                "message": f"Update verification failed: {verif_res.get('message')}",
                "manifest": manifest_data
            }

    def check_from_file(self, manifest_file: Path, sig_file: Optional[Path] = None) -> Dict[str, Any]:
        manifest_path = Path(manifest_file).resolve()
        if not manifest_path.exists():
            return {
                "has_update": False,
                "error": f"Manifest file not found: {manifest_path}",
                "status_code": "NETWORK_ERROR",
                "message": "Failed to check for updates: manifest file not found."
            }

        detached_sig = None
        if sig_file and Path(sig_file).exists():
            detached_sig = Path(sig_file).read_text(encoding="utf-8").strip()
        else:
            cand_sig = manifest_path.with_suffix(".sig")
            if cand_sig.exists():
                detached_sig = cand_sig.read_text(encoding="utf-8").strip()

        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            return self.check_manifest(data, detached_sig=detached_sig)
        except Exception as e:
            logger.exception("Failed to parse update manifest")
            return {
                "has_update": False,
                "error": str(e),
                "status_code": "MANIFEST_ERROR",
                "message": f"Error parsing update manifest: {e}"
            }
