"""Cryptographic Release Verifier for LottoLab.

Verifies release manifest authenticity using Ed25519 public key verification
and ensures release artifact integrity via SHA-256 hash checks.
"""
from __future__ import annotations
import base64
import copy
import hashlib
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519

from .release_keys import (
    TRUSTED_RELEASE_KEYS,
    get_trusted_public_key,
    is_key_trusted,
    is_key_revoked
)

logger = logging.getLogger(__name__)

def canonical_manifest_bytes(manifest_data: Dict[str, Any]) -> bytes:
    """Produces deterministic canonical bytes of manifest excluding dynamic signature blocks."""
    cleaned = copy.deepcopy(manifest_data)
    # Strip signature fields from canonical representation
    cleaned.pop("signing", None)
    cleaned.pop("signature", None)
    cleaned.pop("signature_b64", None)
    return json.dumps(cleaned, sort_keys=True, separators=(",", ":")).encode("utf-8")

def verify_manifest_signature(
    manifest_data: Dict[str, Any],
    detached_sig_b64: Optional[str] = None,
    key_id: Optional[str] = None,
    trusted_keys_override: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Verifies the Ed25519 signature of a release manifest.
    
    Returns a dictionary with status codes:
    - SIGNATURE_VALID: Cryptographically verified against a trusted key.
    - SIGNATURE_INVALID: Cryptographic signature mismatch (tampering detected).
    - UNKNOWN_SIGNING_KEY: Key ID is not recognized in trusted keystore.
    - KEY_REVOKED: Key ID was explicitly revoked.
    - MISSING_SIGNATURE: No signature supplied or found in manifest.
    - SCHEMA_INVALID: Missing required manifest fields.
    """
    if not isinstance(manifest_data, dict):
        return {
            "valid": False,
            "status": "SCHEMA_INVALID",
            "message": "Manifest data must be a dictionary."
        }

    # Extract signing metadata
    signing_block = manifest_data.get("signing", {})
    target_key_id = key_id or signing_block.get("key_id")
    target_sig_b64 = detached_sig_b64 or signing_block.get("signature_b64") or signing_block.get("signature")

    if not target_sig_b64:
        return {
            "valid": False,
            "status": "MISSING_SIGNATURE",
            "message": "No cryptographic signature found in manifest or detached file."
        }

    if not target_key_id:
        return {
            "valid": False,
            "status": "SCHEMA_INVALID",
            "message": "Missing key_id in signature metadata."
        }

    # Step 3: Immediate Revocation Gate - STOP TRUST EVALUATION
    keys_store = trusted_keys_override if trusted_keys_override is not None else TRUSTED_RELEASE_KEYS
    if is_key_revoked(target_key_id) or (target_key_id in keys_store and keys_store[target_key_id].get("status") == "REVOKED"):
        return {
            "valid": False,
            "status": "KEY_REVOKED",
            "key_id": target_key_id,
            "message": f"Signing key '{target_key_id}' has been permanently REVOKED. Trust evaluation halted."
        }

    # Step 4: Unknown Key Check
    key_meta = keys_store.get(target_key_id)
    if not key_meta:
        return {
            "valid": False,
            "status": "UNKNOWN_SIGNING_KEY",
            "key_id": target_key_id,
            "message": f"Signing key '{target_key_id}' is not in the trusted keys registry."
        }

    # Retrieve public key object
    try:
        raw_b64 = key_meta.get("public_key_raw_b64", "")
        raw_bytes = base64.b64decode(raw_b64)
        public_key = ed25519.Ed25519PublicKey.from_public_bytes(raw_bytes)
    except Exception as e:
        return {
            "valid": False,
            "status": "KEY_INVALID",
            "key_id": target_key_id,
            "message": f"Failed to instantiate public key object: {e}"
        }

    # Decode signature bytes
    try:
        cleaned_sig_b64 = target_sig_b64.strip()
        sig_bytes = base64.b64decode(cleaned_sig_b64)
        if len(sig_bytes) != 64:
            return {
                "valid": False,
                "status": "SIGNATURE_INVALID",
                "key_id": target_key_id,
                "message": f"Invalid Ed25519 signature length ({len(sig_bytes)} bytes, expected 64)."
            }
    except Exception as e:
        return {
            "valid": False,
            "status": "SIGNATURE_INVALID",
            "key_id": target_key_id,
            "message": f"Malformed base64 signature: {e}"
        }

    # Deterministic canonical serialization
    canonical_data = canonical_manifest_bytes(manifest_data)

    # Cryptographic verification
    try:
        public_key.verify(sig_bytes, canonical_data)
        return {
            "valid": True,
            "status": "SIGNATURE_VALID",
            "key_id": target_key_id,
            "algorithm": key_meta.get("algorithm", "Ed25519"),
            "fingerprint": key_meta.get("fingerprint_sha256"),
            "message": f"Ed25519 signature verified successfully using key {target_key_id}."
        }
    except InvalidSignature:
        return {
            "valid": False,
            "status": "SIGNATURE_INVALID",
            "key_id": target_key_id,
            "message": f"Cryptographic signature verification FAILED for key {target_key_id}. Content has been tampered with or corrupted."
        }
    except Exception as e:
        return {
            "valid": False,
            "status": "VERIFICATION_ERROR",
            "key_id": target_key_id,
            "message": f"Unexpected verification error: {e}"
        }

def verify_release_files(
    manifest_data: Dict[str, Any],
    base_dir: Path
) -> Dict[str, Any]:
    """Verifies all files listed in manifest against their filesystem targets."""
    base_dir = Path(base_dir).resolve()
    if not base_dir.exists():
        return {
            "valid": False,
            "status": "BASE_DIR_NOT_FOUND",
            "message": f"Release directory does not exist: {base_dir}"
        }

    files_dict = manifest_data.get("files", {})
    files_checked = 0

    for rel_path, meta in files_dict.items():
        file_path = base_dir / rel_path
        if not file_path.exists():
            return {
                "valid": False,
                "status": "ARTIFACT_MISSING",
                "file": rel_path,
                "message": f"Required release file missing: {rel_path}"
            }

        # Size check
        expected_size = meta.get("size_bytes")
        if expected_size is not None:
            actual_size = file_path.stat().st_size
            if actual_size != expected_size:
                return {
                    "valid": False,
                    "status": "ARTIFACT_SIZE_MISMATCH",
                    "file": rel_path,
                    "expected_size": expected_size,
                    "actual_size": actual_size,
                    "message": f"Size mismatch for {rel_path}: expected {expected_size}, got {actual_size} bytes"
                }

        # SHA-256 check
        expected_sha = meta.get("sha256")
        if expected_sha:
            with open(file_path, "rb") as f:
                actual_sha = hashlib.sha256(f.read()).hexdigest().lower()
            if actual_sha != expected_sha.lower():
                return {
                    "valid": False,
                    "status": "ARTIFACT_HASH_MISMATCH",
                    "file": rel_path,
                    "expected_sha": expected_sha,
                    "actual_sha": actual_sha,
                    "message": f"SHA-256 hash mismatch for {rel_path}!\nExpected: {expected_sha}\nActual:   {actual_sha}"
                }

        files_checked += 1

    return {
        "valid": True,
        "status": "FILES_VERIFIED",
        "files_checked": files_checked,
        "message": f"Successfully verified {files_checked} release files."
    }

def verify_full_release(
    manifest_file: Path,
    detached_sig_file: Optional[Path] = None,
    files_dir: Optional[Path] = None
) -> Dict[str, Any]:
    """Complete end-to-end release manifest and file verification."""
    manifest_path = Path(manifest_file).resolve()
    if not manifest_path.exists():
        return {
            "valid": False,
            "status": "MANIFEST_NOT_FOUND",
            "message": f"Manifest file not found: {manifest_path}"
        }

    try:
        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as e:
        return {
            "valid": False,
            "status": "MANIFEST_PARSE_ERROR",
            "message": f"Failed to parse manifest JSON: {e}"
        }

    sig_b64 = None
    if detached_sig_file and Path(detached_sig_file).exists():
        sig_b64 = Path(detached_sig_file).read_text(encoding="utf-8").strip()

    sig_res = verify_manifest_signature(manifest_data, detached_sig_b64=sig_b64)
    if not sig_res["valid"]:
        return sig_res

    if files_dir:
        files_res = verify_release_files(manifest_data, files_dir)
        if not files_res["valid"]:
            return files_res
        return {
            "valid": True,
            "status": "FULL_RELEASE_VERIFIED",
            "signature": sig_res,
            "files": files_res,
            "message": "Release manifest signature and all artifacts verified successfully."
        }

    return sig_res
