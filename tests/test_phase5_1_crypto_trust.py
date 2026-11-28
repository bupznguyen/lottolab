"""Unit & Adversarial Tests for Phase 5.1 Cryptographic Release Trust.

Covers:
- Ed25519 manifest signature generation and verification
- 1-byte manifest tampering detection (SIGNATURE_INVALID)
- 1-byte signature tampering detection (SIGNATURE_INVALID)
- Unknown signing key detection (UNKNOWN_SIGNING_KEY)
- Revoked key rejection (KEY_REVOKED)
- File artifact size and SHA-256 verification (ARTIFACT_SIZE_MISMATCH, ARTIFACT_HASH_MISMATCH)
- Strict private key exclusion audit (Zero private key leakage in repo)
- UpdateChecker cryptographic states and invariant (can_auto_install is ALWAYS False)
- Canonical serialization determinism
"""
import base64
import copy
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from lotto_lab.version import APP_VERSION, PLATFORM
from lotto_lab.release_keys import (
    TRUSTED_RELEASE_KEYS,
    ACTIVE_KEY_ID,
    get_trusted_public_key,
    is_key_trusted
)
from lotto_lab.release_verifier import (
    canonical_manifest_bytes,
    verify_manifest_signature,
    verify_release_files,
    verify_full_release
)
from lotto_lab.update_checker import UpdateChecker

class TestPhase51CryptoTrust(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.test_root = Path(self.temp_dir)

        # Generate a test ephemeral keypair for adversarial tests
        self.test_priv = ed25519.Ed25519PrivateKey.generate()
        self.test_pub = self.test_priv.public_key()
        self.raw_pub_bytes = self.test_pub.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        self.test_fingerprint = hashlib.sha256(self.raw_pub_bytes).hexdigest()
        self.test_key_id = f"ed25519-{self.test_fingerprint[:8]}"
        self.raw_pub_b64 = base64.b64encode(self.raw_pub_bytes).decode("ascii")

        self.mock_keystore = {
            self.test_key_id: {
                "key_id": self.test_key_id,
                "algorithm": "Ed25519",
                "public_key_raw_b64": self.raw_pub_b64,
                "fingerprint_sha256": self.test_fingerprint,
                "status": "ACTIVE",
                "role": "RELEASE_SIGNING"
            }
        }

        # Sample test manifest
        self.sample_manifest = {
            "manifest_version": 3,
            "app_name": "LottoLab",
            "version": "0.5.1",
            "channel": "stable",
            "platform": "win-x64",
            "files": {
                "LottoLab.exe": {
                    "size_bytes": 100,
                    "sha256": "abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890"
                }
            }
        }

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_canonical_manifest_bytes_determinism(self):
        """Canonical serialization must produce identical bytes regardless of key insertion order or signing block."""
        d1 = {"b": 2, "a": 1, "nested": {"y": 20, "x": 10}}
        d2 = {"a": 1, "nested": {"x": 10, "y": 20}, "b": 2}
        d3 = copy.deepcopy(d1)
        d3["signing"] = {"key_id": "test", "signature_b64": "XYZ"}

        c1 = canonical_manifest_bytes(d1)
        c2 = canonical_manifest_bytes(d2)
        c3 = canonical_manifest_bytes(d3)

        self.assertEqual(c1, c2)
        self.assertEqual(c1, c3)
        self.assertNotIn(b"signing", c3)

    def test_valid_manifest_signature_verification(self):
        """Valid manifest signed with private key must verify successfully."""
        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = self.test_priv.sign(canonical_data)
        sig_b64 = base64.b64encode(sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": self.test_key_id,
            "signature_b64": sig_b64
        }

        res = verify_manifest_signature(manifest, trusted_keys_override=self.mock_keystore)
        self.assertTrue(res["valid"])
        self.assertEqual(res["status"], "SIGNATURE_VALID")
        self.assertEqual(res["key_id"], self.test_key_id)

    def test_manifest_tampering_fails_verification(self):
        """Altering a single byte in manifest must cause SIGNATURE_INVALID."""
        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = self.test_priv.sign(canonical_data)
        sig_b64 = base64.b64encode(sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": self.test_key_id,
            "signature_b64": sig_b64
        }

        # Tamper with version field
        manifest["version"] = "0.5.2"

        res = verify_manifest_signature(manifest, trusted_keys_override=self.mock_keystore)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "SIGNATURE_INVALID")

    def test_signature_tampering_fails_verification(self):
        """Altering a byte in the signature string must cause SIGNATURE_INVALID."""
        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = self.test_priv.sign(canonical_data)
        sig_bytes = bytearray(sig)
        sig_bytes[0] ^= 0xFF  # Flip bits in first byte
        corrupted_b64 = base64.b64encode(sig_bytes).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": self.test_key_id,
            "signature_b64": corrupted_b64
        }

        res = verify_manifest_signature(manifest, trusted_keys_override=self.mock_keystore)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "SIGNATURE_INVALID")

    def test_unknown_signing_key_rejection(self):
        """Manifest signed by an untrusted/unknown key must be rejected with UNKNOWN_SIGNING_KEY."""
        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = self.test_priv.sign(canonical_data)
        sig_b64 = base64.b64encode(sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": "ed25519-unknown99",
            "signature_b64": sig_b64
        }

        res = verify_manifest_signature(manifest, trusted_keys_override=self.mock_keystore)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "UNKNOWN_SIGNING_KEY")

    def test_revoked_key_rejection(self):
        """Manifest signed by a revoked key must be rejected with KEY_REVOKED."""
        revoked_keystore = copy.deepcopy(self.mock_keystore)
        revoked_keystore[self.test_key_id]["status"] = "REVOKED"

        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = self.test_priv.sign(canonical_data)
        sig_b64 = base64.b64encode(sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": self.test_key_id,
            "signature_b64": sig_b64
        }

        res = verify_manifest_signature(manifest, trusted_keys_override=revoked_keystore)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "KEY_REVOKED")

    def test_release_files_integrity_verification(self):
        """File verification must pass when hashes match and fail when hashes or sizes mismatch."""
        release_dir = self.test_root / "release_test"
        release_dir.mkdir()

        file_a = release_dir / "app.exe"
        content_a = b"LottoLabExecutableBinaryPayload"
        file_a.write_bytes(content_a)
        sha_a = hashlib.sha256(content_a).hexdigest()

        file_b = release_dir / "data.dat"
        content_b = b"ResearchData12345"
        file_b.write_bytes(content_b)
        sha_b = hashlib.sha256(content_b).hexdigest()

        manifest = {
            "files": {
                "app.exe": {"size_bytes": len(content_a), "sha256": sha_a},
                "data.dat": {"size_bytes": len(content_b), "sha256": sha_b}
            }
        }

        # 1. Matching files -> Pass
        res1 = verify_release_files(manifest, release_dir)
        self.assertTrue(res1["valid"])
        self.assertEqual(res1["status"], "FILES_VERIFIED")
        self.assertEqual(res1["files_checked"], 2)

        # 2. Altered content -> Hash mismatch
        file_a.write_bytes(b"TamperedContentInsideAppExe")
        res2 = verify_release_files(manifest, release_dir)
        self.assertFalse(res2["valid"])
        self.assertIn(res2["status"], ("ARTIFACT_HASH_MISMATCH", "ARTIFACT_SIZE_MISMATCH"))

        # Restore size but change 1 byte
        tampered_same_size = b"LottoLabExecutableBinaryPayloaX"
        file_a.write_bytes(tampered_same_size)
        res3 = verify_release_files(manifest, release_dir)
        self.assertFalse(res3["valid"])
        self.assertEqual(res3["status"], "ARTIFACT_HASH_MISMATCH")

        # 3. Missing file
        file_a.write_bytes(content_a)  # restore file_a
        file_b.unlink()
        res4 = verify_release_files(manifest, release_dir)
        self.assertFalse(res4["valid"])
        self.assertEqual(res4["status"], "ARTIFACT_MISSING")

    def test_private_key_exclusion_scan(self):
        """Security Audit: Ensure NO private keys reside inside D:\\AI\\LottoLab."""
        repo_root = Path(__file__).resolve().parent.parent
        self.assertTrue(repo_root.exists())

        prefix = b"BEGIN "
        forbidden_markers = [
            prefix + b"ENCRYPTED PRIVATE KEY",
            prefix + b"PRIVATE KEY",
            prefix + b"OPENSSH PRIVATE KEY",
            prefix + b"EC PRIVATE KEY"
        ]

        scanned_count = 0
        for dirpath, dirnames, filenames in os.walk(repo_root):
            # Skip virtualenv and dist
            dirnames[:] = [d for d in dirnames if d not in (".venv", "dist", ".git", "__pycache__")]
            for f in filenames:
                p = Path(dirpath) / f
                if p.name in ("test_phase5_1_crypto_trust.py", "package_release_v5.py"):
                    continue
                # Fail if any private key extension found
                if p.suffix.lower() in (".pem", ".key") and "test" not in p.name.lower():
                    # Check content
                    content = p.read_bytes()
                    for marker in forbidden_markers:
                        self.assertNotIn(
                            marker, content,
                            f"SECURITY BREACH: Private key marker found in {p}"
                        )
                elif p.suffix.lower() in (".py", ".json", ".txt"):
                    try:
                        content = p.read_bytes()
                        for marker in forbidden_markers:
                            self.assertNotIn(
                                marker, content,
                                f"SECURITY BREACH: Private key marker found in {p}"
                            )
                    except Exception:
                        pass
                scanned_count += 1

        self.assertGreater(scanned_count, 20, "Should have scanned repository files")

    def test_update_checker_cryptographic_states(self):
        """UpdateChecker must evaluate cryptographic trust correctly across all release states."""
        checker = UpdateChecker(current_version="0.5.1", platform="win-x64")

        # 1. No update
        up_to_date = {"version": "0.5.1", "platform": "win-x64"}
        res1 = checker.check_manifest(up_to_date)
        self.assertFalse(res1["has_update"])
        self.assertEqual(res1["status_code"], "NO_UPDATE")
        self.assertFalse(res1["can_auto_install"])

        # 2. Update available but unverified (no signing block)
        unverified_update = {"version": "0.6.0", "platform": "win-x64", "signature_status": "NOT_CONFIGURED"}
        res2 = checker.check_manifest(unverified_update)
        self.assertTrue(res2["has_update"])
        self.assertEqual(res2["status_code"], "UPDATE_AVAILABLE_UNVERIFIED")
        self.assertFalse(res2["can_auto_install"])

        # 3. Active key check (if rotated and populated)
        active_key_id = ACTIVE_KEY_ID
        if active_key_id:
            active_pub = get_trusted_public_key(active_key_id)
            self.assertIsNotNone(active_pub)
            self.assertTrue(is_key_trusted(active_key_id))

        # 4. Unknown key on update
        unknown_signed = {
            "version": "0.6.0",
            "platform": "win-x64",
            "signing": {
                "key_id": "ed25519-unknown888",
                "signature_b64": "dGVzdHNpZ25hdHVyZQ=="
            }
        }
        res4 = checker.check_manifest(unknown_signed)
        self.assertTrue(res4["has_update"])
        self.assertEqual(res4["status_code"], "UNKNOWN_SIGNING_KEY")
        self.assertFalse(res4["can_auto_install"])

        # 5. Policy Invariant: can_auto_install must be strictly False across all states
        for r in [res1, res2, res4]:
            self.assertFalse(r["can_auto_install"], "can_auto_install must always be False")
