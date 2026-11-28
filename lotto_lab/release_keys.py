"""Embedded Public Cryptographic Verification Keys for LottoLab Releases.

This module contains the embedded public verification keys used to verify
release manifests and software updates.

SECURITY INVARIANTS:
1. ONLY public keys and metadata are embedded here.
2. The corresponding private signing keys are strictly held offline in:
   D:\\LottoLabSigning\\private\\
3. Revoked keys are permanently tracked in REVOKED_RELEASE_KEYS and rejected.
"""
from __future__ import annotations
import base64
import hashlib
from typing import Dict, Any, Optional

from cryptography.hazmat.primitives.asymmetric import ed25519

# Active release signing key (Rotated in Phase 5.1R)
ACTIVE_KEY_ID: str = "ed25519-89bf2811"

ACTIVE_RELEASE_KEYS: Dict[str, Dict[str, Any]] = {
    "ed25519-89bf2811": {
        "key_id": "ed25519-89bf2811",
        "algorithm": "Ed25519",
        "public_key_raw_b64": "Z879kwPV01DASZ3H2QwdWNpsgw9UqTmYND0Bb9FMiCw=",
        "fingerprint_sha256": "89bf28113b30c9f76a337b47f1aad96833d1f9125e0e4abf6d202ef47d29b50f",
        "status": "ACTIVE",
        "role": "RELEASE_SIGNING",
        "created_at_utc": "2026-10-08T14:41:28Z",
        "description": "Rotated primary release signing key for LottoLab v0.5.2+"
    }
}

# Permanently revoked release signing keys
REVOKED_RELEASE_KEYS: Dict[str, Dict[str, Any]] = {
    "ed25519-cc3dd797": {
        "key_id": "ed25519-cc3dd797",
        "algorithm": "Ed25519",
        "public_key_raw_b64": "IKPSnGI6kai4oXZydvUUGC7hNJ863xYtVH+qpiru4UI=",
        "fingerprint_sha256": "cc3dd7970952e356a0acb4afa53623baed815c193efb1bd3f4f174776c5231eb",
        "status": "REVOKED",
        "reason": "SIGNING_CREDENTIAL_PASSPHRASE_EXPOSURE",
        "revoked_at_utc": "2026-10-08T14:31:00Z",
        "first_affected_release": "0.5.1",
        "role": "RELEASE_SIGNING",
        "description": "Compromised Phase 5.1 signing key - PERMANENTLY REVOKED"
    }
}

# Keystore alias
TRUSTED_RELEASE_KEYS = ACTIVE_RELEASE_KEYS

def get_key_entry(key_id: str) -> Optional[Dict[str, Any]]:
    if key_id in REVOKED_RELEASE_KEYS:
        return REVOKED_RELEASE_KEYS[key_id]
    return ACTIVE_RELEASE_KEYS.get(key_id)

def is_key_revoked(key_id: str) -> bool:
    if key_id in REVOKED_RELEASE_KEYS:
        return True
    entry = ACTIVE_RELEASE_KEYS.get(key_id)
    if entry and entry.get("status") == "REVOKED":
        return True
    return False

def is_key_trusted(key_id: str) -> bool:
    if is_key_revoked(key_id):
        return False
    entry = ACTIVE_RELEASE_KEYS.get(key_id)
    if not entry:
        return False
    return entry.get("status") in ("ACTIVE", "RETIRED")

def is_key_active(key_id: str) -> bool:
    if is_key_revoked(key_id):
        return False
    entry = ACTIVE_RELEASE_KEYS.get(key_id)
    if not entry:
        return False
    return entry.get("status") == "ACTIVE"

def get_active_key_id() -> str:
    return ACTIVE_KEY_ID

def get_trusted_public_key(key_id: str) -> Optional[ed25519.Ed25519PublicKey]:
    """Retrieves and instantiates the Ed25519PublicKey object for an active trusted key."""
    if is_key_revoked(key_id):
        return None
    entry = ACTIVE_RELEASE_KEYS.get(key_id)
    if not entry:
        return None
    raw_b64 = entry.get("public_key_raw_b64", "")
    try:
        raw_bytes = base64.b64decode(raw_b64)
        expected_fp = entry.get("fingerprint_sha256")
        if expected_fp and hashlib.sha256(raw_bytes).hexdigest() != expected_fp:
            return None
        return ed25519.Ed25519PublicKey.from_public_bytes(raw_bytes)
    except Exception:
        return None

def get_revoked_public_key(key_id: str) -> Optional[ed25519.Ed25519PublicKey]:
    """Retrieves public key for a revoked key strictly for forensic validation."""
    entry = REVOKED_RELEASE_KEYS.get(key_id)
    if not entry:
        return None
    raw_b64 = entry.get("public_key_raw_b64", "")
    try:
        raw_bytes = base64.b64decode(raw_b64)
        return ed25519.Ed25519PublicKey.from_public_bytes(raw_bytes)
    except Exception:
        return None

def list_trusted_keys() -> list[Dict[str, Any]]:
    return [
        {
            "key_id": k,
            "algorithm": v.get("algorithm"),
            "fingerprint": v.get("fingerprint_sha256"),
            "status": v.get("status"),
            "role": v.get("role")
        }
        for k, v in ACTIVE_RELEASE_KEYS.items()
    ]

def list_revoked_keys() -> list[Dict[str, Any]]:
    return [
        {
            "key_id": k,
            "algorithm": v.get("algorithm"),
            "fingerprint": v.get("fingerprint_sha256"),
            "status": "REVOKED",
            "reason": v.get("reason"),
            "revoked_at_utc": v.get("revoked_at_utc")
        }
        for k, v in REVOKED_RELEASE_KEYS.items()
    ]
