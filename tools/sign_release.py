"""Ed25519 Release Signing Tool for LottoLab.

Loads an encrypted Ed25519 private key, cryptographically signs a release manifest,
writes the detached signature (.sig), updates the embedded signing block,
and self-verifies the result against the embedded public key registry.

SECURITY INVARIANT:
The signing private key is loaded from an offline path outside the application repo:
    D:\\LottoLabSigning\\private\\lotto-release-ed25519.pem
The private key MUST NEVER be saved into D:\\AI\\LottoLab or release distribution packages.
"""
from __future__ import annotations
import argparse
import base64
import getpass
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lotto_lab.release_verifier import canonical_manifest_bytes, verify_manifest_signature

DEFAULT_PRIVATE_KEY_PATH = Path("D:/LottoLabSigning/private/lotto-release-ed25519-v2.pem")
DEFAULT_SIGNED_ARCHIVE_DIR = Path("D:/LottoLabSigning/signed-manifests")

def sign_manifest(
    manifest_path: Path,
    private_key_path: Path = DEFAULT_PRIVATE_KEY_PATH,
    output_sig_path: Path | None = None
) -> dict:
    manifest_path = Path(manifest_path).resolve()
    private_key_path = Path(private_key_path).resolve()

    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")

    if not private_key_path.exists():
        raise FileNotFoundError(f"Signing private key not found: {private_key_path}")

    # Passphrase acquisition strictly via interactive getpass (NO env var, NO CLI arg, NO fallback)
    passphrase = getpass.getpass("Enter release signing passphrase: ")
    if not passphrase:
        raise ValueError("Passphrase cannot be empty.")

    # Load encrypted private key
    pem_data = private_key_path.read_bytes()
    private_key = serialization.load_pem_private_key(
        pem_data,
        password=passphrase.encode("utf-8")
    )
    if not isinstance(private_key, ed25519.Ed25519PrivateKey):
        raise TypeError("Loaded key is not an Ed25519 private key.")

    # Derive public key info to compute key_id
    public_key = private_key.public_key()
    raw_public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )
    fingerprint = hashlib.sha256(raw_public_bytes).hexdigest()
    key_id = f"ed25519-{fingerprint[:8]}"

    # Load manifest data
    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Compute canonical bytes
    canonical_data = canonical_manifest_bytes(manifest_data)

    # Sign using Ed25519
    signature_bytes = private_key.sign(canonical_data)
    sig_b64 = base64.b64encode(signature_bytes).decode("ascii")

    # Embed signing metadata into manifest
    manifest_data["signing"] = {
        "algorithm": "Ed25519",
        "key_id": key_id,
        "signature_b64": sig_b64,
        "signed_at_utc": datetime.now(timezone.utc).isoformat()
    }

    # Write updated manifest with signing block
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

    # Write detached signature file (.sig)
    if output_sig_path is None:
        output_sig_path = manifest_path.with_suffix(".sig")
    output_sig_path = Path(output_sig_path).resolve()
    output_sig_path.write_text(f"{sig_b64}\n", encoding="utf-8")

    # Self-verify the signed manifest immediately
    verif = verify_manifest_signature(manifest_data, detached_sig_b64=sig_b64)
    if not verif["valid"]:
        raise RuntimeError(f"IMMEDIATE SELF-VERIFICATION FAILED: {verif['message']}")

    # Backup signed manifest to offline archive if available
    try:
        DEFAULT_SIGNED_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        archive_name = f"{manifest_path.stem}_{key_id}_{ts}.json"
        shutil.copy2(manifest_path, DEFAULT_SIGNED_ARCHIVE_DIR / archive_name)
    except Exception as e:
        print(f"Warning: could not archive signed manifest: {e}", file=sys.stderr)

    return {
        "manifest_path": str(manifest_path),
        "detached_sig_path": str(output_sig_path),
        "key_id": key_id,
        "algorithm": "Ed25519",
        "fingerprint": fingerprint,
        "signature_b64": sig_b64,
        "verification_status": verif["status"]
    }

def main():
    parser = argparse.ArgumentParser(description="Sign LottoLab Release Manifest using Ed25519")
    parser.add_argument("manifest", type=Path, help="Path to release-manifest-v3.json to sign")
    parser.add_argument("--key", type=Path, default=DEFAULT_PRIVATE_KEY_PATH, help="Path to encrypted private key PEM")
    parser.add_argument("--sig-out", type=Path, default=None, help="Path for detached signature file")
    args = parser.parse_args()

    try:
        res = sign_manifest(args.manifest, private_key_path=args.key, output_sig_path=args.sig_out)
        print("=== Release Manifest Cryptographically Signed ===")
        print(f"Manifest:     {res['manifest_path']}")
        print(f"Detached Sig: {res['detached_sig_path']}")
        print(f"Key ID:       {res['key_id']}")
        print(f"Fingerprint:  {res['fingerprint']}")
        print(f"Verification: {res['verification_status']} (SELF-TEST PASSED)")
    except Exception as e:
        print(f"Signing failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
