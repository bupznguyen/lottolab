"""Ed25519 Release Signing Key Generation Tool for LottoLab.

Generates an Ed25519 asymmetric keypair for signing release manifests.
The private key is encrypted using PKCS8 with BestAvailableEncryption.

SECURITY INVARIANT:
The private key is stored strictly outside the application repository at:
    D:\\LottoLabSigning\\private\\lotto-release-ed25519.pem
NEVER commit, copy, or bundle the private key into D:\\AI\\LottoLab or release archives.
"""
from __future__ import annotations
import argparse
import base64
import getpass
import hashlib
import json
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

DEFAULT_PRIVATE_KEY_PATH = Path("D:/LottoLabSigning/private/lotto-release-ed25519-v2.pem")
DEFAULT_PUBLIC_KEY_PATH = Path("D:/LottoLabSigning/public/lotto-release-ed25519-v2.pub")
DEFAULT_PUBLIC_META_PATH = Path("D:/LottoLabSigning/public/lotto-release-ed25519-v2.json")

def generate_keypair(
    private_path: Path = DEFAULT_PRIVATE_KEY_PATH,
    public_path: Path = DEFAULT_PUBLIC_KEY_PATH,
    meta_path: Path = DEFAULT_PUBLIC_META_PATH,
    force: bool = False
) -> dict:
    private_path = Path(private_path).resolve()
    public_path = Path(public_path).resolve()
    meta_path = Path(meta_path).resolve()

    # Safety: Refuse to place private key inside repo
    repo_root = Path(__file__).resolve().parent.parent
    if repo_root in private_path.parents or private_path == repo_root:
        raise ValueError(f"SECURITY VIOLATION: Private key cannot reside inside repository: {private_path}")

    if private_path.exists() and not force:
        raise FileExistsError(
            f"Private key already exists at {private_path}. Refusing to overwrite without --force."
        )

    # Acquire passphrase strictly via interactive getpass (NO env var, NO CLI arg, NO fallback)
    passphrase1 = getpass.getpass("Enter passphrase to encrypt release private key: ")
    passphrase2 = getpass.getpass("Confirm passphrase: ")
    if passphrase1 != passphrase2:
        raise ValueError("Passphrases do not match.")
    passphrase = passphrase1

    if len(passphrase) < 8:
        raise ValueError("Passphrase must be at least 8 characters long.")

    # Generate Ed25519 keypair
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()

    # Encrypt private key with PKCS8
    pem_private = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(passphrase.encode("utf-8"))
    )

    # Raw public bytes and fingerprint
    raw_public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )
    pem_public = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    fingerprint = hashlib.sha256(raw_public_bytes).hexdigest()
    key_id = f"ed25519-{fingerprint[:8]}"
    raw_b64 = base64.b64encode(raw_public_bytes).decode("ascii")

    # Ensure parent directories exist
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)

    # Write private key
    private_path.write_bytes(pem_private)

    # Write public key (PEM)
    public_path.write_bytes(pem_public)

    # Write public metadata JSON
    meta_info = {
        "key_id": key_id,
        "algorithm": "Ed25519",
        "fingerprint_sha256": fingerprint,
        "public_key_raw_b64": raw_b64,
        "public_key_pem_file": public_path.name,
        "status": "ACTIVE",
        "role": "RELEASE_SIGNING"
    }
    meta_path.write_text(json.dumps(meta_info, indent=2), encoding="utf-8")

    return meta_info

def main():
    parser = argparse.ArgumentParser(description="Generate Ed25519 Release Signing Keypair")
    parser.add_argument("--private-out", type=Path, default=DEFAULT_PRIVATE_KEY_PATH, help="Path for private key PEM")
    parser.add_argument("--public-out", type=Path, default=DEFAULT_PUBLIC_KEY_PATH, help="Path for public key PEM")
    parser.add_argument("--meta-out", type=Path, default=DEFAULT_PUBLIC_META_PATH, help="Path for public metadata JSON")
    parser.add_argument("--force", action="store_true", help="Overwrite existing private key")
    args = parser.parse_args()

    try:
        info = generate_keypair(args.private_out, args.public_out, args.meta_out, force=args.force)
        print("=== Ed25519 Release Keypair Successfully Generated ===")
        print(f"Key ID:             {info['key_id']}")
        print(f"Algorithm:          {info['algorithm']}")
        print(f"SHA-256 Fingerprint:{info['fingerprint_sha256']}")
        print(f"Raw Public (b64):   {info['public_key_raw_b64']}")
        print(f"Private Key Path:   {args.private_out} (ENCRYPTED PKCS8)")
        print(f"Public Key Path:    {args.public_out}")
        print(f"Public Meta Path:   {args.meta_out}")
        print("\nNext: Embed this public key into lotto_lab/release_keys.py.")
    except Exception as e:
        print(f"Key generation failed: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
