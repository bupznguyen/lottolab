"""Tests for Revoked Release Signing Key Rejection.

Ensures that any manifest signed by or referencing a revoked key
(specifically ed25519-cc3dd797) is strictly rejected with KEY_REVOKED,
even if the cryptographic signature is mathematically valid.
"""
import base64
import copy
import hashlib
import json
import unittest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from lotto_lab.release_keys import REVOKED_RELEASE_KEYS, is_key_revoked, is_key_trusted
from lotto_lab.release_verifier import canonical_manifest_bytes, verify_manifest_signature

class TestRevokedReleaseKey(unittest.TestCase):
    def setUp(self):
        # Generate an ephemeral test keypair acting as a simulated revoked key
        self.sim_priv = ed25519.Ed25519PrivateKey.generate()
        self.sim_pub = self.sim_priv.public_key()
        raw_pub = self.sim_pub.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )
        self.sim_fp = hashlib.sha256(raw_pub).hexdigest()
        self.sim_key_id = f"ed25519-{self.sim_fp[:8]}"
        self.sim_raw_b64 = base64.b64encode(raw_pub).decode("ascii")

        self.mock_store = {
            self.sim_key_id: {
                "key_id": self.sim_key_id,
                "algorithm": "Ed25519",
                "public_key_raw_b64": self.sim_raw_b64,
                "fingerprint_sha256": self.sim_fp,
                "status": "REVOKED",
                "reason": "TEST_REVOCATION"
            }
        }

        self.sample_manifest = {
            "manifest_version": 3,
            "app_name": "LottoLab",
            "version": "0.5.2",
            "platform": "win-x64",
            "files": {}
        }

    def test_revoked_key_registry_contains_compromised_key(self):
        """Compromised key ed25519-cc3dd797 must be present in REVOKED_RELEASE_KEYS."""
        self.assertIn("ed25519-cc3dd797", REVOKED_RELEASE_KEYS)
        entry = REVOKED_RELEASE_KEYS["ed25519-cc3dd797"]
        self.assertEqual(entry["status"], "REVOKED")
        self.assertTrue(is_key_revoked("ed25519-cc3dd797"))
        self.assertFalse(is_key_trusted("ed25519-cc3dd797"))

    def test_manifest_referencing_revoked_production_key_rejected(self):
        """Manifest claiming to be signed by ed25519-cc3dd797 must be rejected with KEY_REVOKED."""
        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": "ed25519-cc3dd797",
            "signature_b64": "A" * 86 + "=="
        }
        res = verify_manifest_signature(manifest)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "KEY_REVOKED")
        self.assertIn("REVOKED", res["message"])

    def test_mathematically_valid_signature_on_revoked_key_still_rejected(self):
        """Even if an attacker possesses the private key and signs validly, verification MUST reject."""
        canonical_data = canonical_manifest_bytes(self.sample_manifest)
        valid_sig = self.sim_priv.sign(canonical_data)
        valid_sig_b64 = base64.b64encode(valid_sig).decode("ascii")

        manifest = copy.deepcopy(self.sample_manifest)
        manifest["signing"] = {
            "algorithm": "Ed25519",
            "key_id": self.sim_key_id,
            "signature_b64": valid_sig_b64
        }

        res = verify_manifest_signature(manifest, trusted_keys_override=self.mock_store)
        self.assertFalse(res["valid"])
        self.assertEqual(res["status"], "KEY_REVOKED")

if __name__ == "__main__":
    unittest.main()
