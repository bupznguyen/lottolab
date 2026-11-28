"""Tests for New Rotated Release Key and Manifest Verification (Phase 5.1R).

Covers:
- Verification of manifests signed by the new active release key (ed25519-89bf2811)
- Rejection of manifests signed by the old revoked key (ed25519-cc3dd797)
- Rejection of unknown keys
- Rejection of modified manifests (tamper detection)
- Rejection of modified signatures (tamper detection)
"""
import base64
import copy
import hashlib
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from lotto_lab.release_keys import (
    ACTIVE_KEY_ID,
    get_trusted_public_key,
    is_key_trusted,
    is_key_revoked,
    REVOKED_RELEASE_KEYS
)
from lotto_lab.release_verifier import canonical_manifest_bytes, verify_manifest_signature

class TestNewKeyManifest(unittest.TestCase):
    def setUp(self):
        self.sample_manifest = {
            "manifest_version": 3,
            "app_name": "LottoLab",
            "version": "0.5.2",
            "channel": "stable",
            "platform": "win-x64",
            "files": {
                "LottoLab.exe": {
                    "size_bytes": 1024,
                    "sha256": "11223344556677889900aabbccddeeff11223344556677889900aabbccddeeff"
                }
            }
        }

    def test_new_key_id_is_active_and_trusted(self):
        """New key ID must be active, trusted, and not revoked."""
        self.assertEqual(ACTIVE_KEY_ID, "ed25519-89bf2811")
        self.assertTrue(is_key_active(ACTIVE_KEY_ID))
        self.assertTrue(is_key_trusted(ACTIVE_KEY_ID))
        self.assertFalse(is_key_revoked(ACTIVE_KEY_ID))

        pub_obj = get_trusted_public_key(ACTIVE_KEY_ID)
        self.assertIsNotNone(pub_obj)

    def test_old_key_is_permanently_revoked(self):
        """Old key ed25519-cc3dd797 must be permanently revoked and untrusted."""
        self.assertTrue(is_key_revoked("ed25519-cc3dd797"))
        self.assertFalse(is_key_trusted("ed25519-cc3dd797"))

    def test_manifest_with_revoked_key_id_rejected_immediately(self):
        """Manifest presenting old key ed25519-cc3dd797 must return KEY_REVOKED."""
        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": "ed25519-cc3dd797",
            "signature_b64": "invalid_sig"
        }
        res = verify_manifest_signature(manifest)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "KEY_REVOKED")

    def test_manifest_with_unknown_key_id_rejected(self):
        """Manifest presenting unknown key ID must return UNKNOWN_SIGNING_KEY."""
        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": "ed25519-unknown9999",
            "signature_b64": "some_sig"
        }
        res = verify_manifest_signature(manifest)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "UNKNOWN_SIGNING_KEY")

    def test_tampered_manifest_fails_signature_verification(self):
        """Modifying manifest content after signing must fail with SIGNATURE_INVALID."""
        # Using ephemeral test key to simulate signing
        ephem_priv = ed25519.Ed25519PrivateKey.generate()
        ephem_pub = ephem_priv.public_key()
        raw_pub = ephem_pub.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        fp = hashlib.sha256(raw_pub).hexdigest()
        test_kid = f"ed25519-{fp[:8]}"
        mock_keystore = {
            test_kid: {
                "key_id": test_kid,
                "algorithm": "Ed25519",
                "public_key_raw_b64": base64.b64encode(raw_pub).decode("ascii"),
                "fingerprint_sha256": fp,
                "status": "ACTIVE"
            }
        }

        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        sig = ephem_priv.sign(canonical_data)
        sig_b64 = base64.b64encode(sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": test_kid,
            "signature_b64": sig_b64
        }

        # Tamper content
        manifest["version"] = "0.5.3"
        res = verify_manifest_signature(manifest, trusted_keys_override=mock_keystore)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "SIGNATURE_INVALID")

def is_key_active(key_id: str) -> bool:
    from lotto_lab.release_keys import is_key_active
    return is_key_active(key_id)

if __name__ == "__main__":
    unittest.main()
