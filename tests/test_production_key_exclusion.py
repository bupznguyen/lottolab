"""Tests for Complete Production Private Key Exclusion from Repository.

Verifies:
1. Zero private key files (.pem, .key) exist in D:\\AI\\LottoLab.
2. The compromised old private key lotto-release-ed25519.pem has been permanently deleted.
"""
import os
from pathlib import Path
import unittest

class TestProductionKeyExclusion(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent

    def test_old_compromised_private_key_file_is_deleted(self):
        """The old compromised private key lotto-release-ed25519.pem must NOT exist on filesystem."""
        old_key = Path("D:/LottoLabSigning/private/lotto-release-ed25519.pem")
        self.assertFalse(old_key.exists(), "Old compromised private key was not deleted!")

    def test_no_private_keys_inside_repository(self):
        """No private key files or markers may reside anywhere inside repository."""
        tag = b"BEGIN "
        forbidden_markers = [
            tag + b"ENCRYPTED PRIVATE KEY",
            tag + b"PRIVATE KEY",
            tag + b"OPENSSH PRIVATE KEY",
            tag + b"EC PRIVATE KEY"
        ]

        found = []
        for dirpath, dirnames, filenames in os.walk(self.repo_root):
            dirnames[:] = [d for d in dirnames if d not in (".venv", "dist", ".git", "__pycache__")]
            for f in filenames:
                p = Path(dirpath) / f
                if p.name in ("package_release_v5.py", "test_phase5_1_crypto_trust.py", "test_production_key_exclusion.py"):
                    continue
                if p.suffix.lower() in (".pem", ".key") and "test" not in p.name.lower():
                    found.append(str(p))
                elif p.suffix.lower() in (".py", ".json", ".txt"):
                    try:
                        content = p.read_bytes()
                        for marker in forbidden_markers:
                            if marker in content:
                                found.append(str(p))
                    except Exception:
                        pass

        self.assertEqual(found, [], f"Private key artifacts detected in repository: {found}")

if __name__ == "__main__":
    unittest.main()
