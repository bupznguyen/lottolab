"""Tests for Rejection of Updates Signed with Old/Compromised Key.

Ensures that UpdateChecker rejects update manifests signed with ed25519-cc3dd797
with status code UPDATE_SIGNING_KEY_REVOKED and strictly disables automatic installation.
"""
import unittest

from lotto_lab.update_checker import UpdateChecker

class TestOldKeyUpdateRejected(unittest.TestCase):
    def setUp(self):
        self.checker = UpdateChecker(current_version="0.5.2", platform="win-x64")

    def test_update_signed_by_compromised_key_rejected(self):
        """Update manifest signed with ed25519-cc3dd797 must return UPDATE_SIGNING_KEY_REVOKED."""
        compromised_update = {
            "version": "0.5.3",
            "platform": "win-x64",
            "signing": {
                "key_id": "ed25519-cc3dd797",
                "signature_b64": "invalid_or_valid_sig"
            }
        }
        res = self.checker.check_manifest(compromised_update)
        self.assertTrue(res["has_update"])
        self.assertEqual(res["status_code"], "UPDATE_SIGNING_KEY_REVOKED")
        self.assertFalse(res["can_auto_install"])
        self.assertIn("SECURITY ALERT", res["message"])
        self.assertIn("UPDATE_SIGNING_KEY_REVOKED", res["message"])

    def test_revoked_key_offers_zero_auto_install(self):
        """Under no circumstances can an update with a revoked key permit auto installation."""
        compromised_update = {
            "version": "0.6.0",
            "platform": "win-x64",
            "signing": {
                "key_id": "ed25519-cc3dd797",
                "signature_b64": "XYZ"
            }
        }
        res = self.checker.check_manifest(compromised_update)
        self.assertFalse(res["can_auto_install"])

if __name__ == "__main__":
    unittest.main()
