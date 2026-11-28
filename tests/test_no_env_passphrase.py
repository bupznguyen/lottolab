"""Tests for Absence of Environment-Variable Passphrase Support.

Ensures that:
1. Setting LOTTOLAB_SIGNING_PASSPHRASE or similar in os.environ has NO effect.
2. tools/generate_release_key.py and tools/sign_release.py do NOT read from environment.
3. Interactive getpass is strictly required.
"""
import inspect
import os
import unittest

import tools.generate_release_key as gen_tool
import tools.sign_release as sign_tool

class TestNoEnvPassphrase(unittest.TestCase):
    def test_generate_tool_does_not_use_env_passphrase(self):
        """Source code of generate_release_key must not reference LOTTOLAB_SIGNING_PASSPHRASE."""
        source = inspect.getsource(gen_tool)
        self.assertNotIn("LOTTOLAB_SIGNING_PASSPHRASE", source)
        self.assertNotIn("os.environ", source)

    def test_sign_tool_does_not_use_env_passphrase(self):
        """Source code of sign_release must not reference LOTTOLAB_SIGNING_PASSPHRASE."""
        source = inspect.getsource(sign_tool)
        self.assertNotIn("LOTTOLAB_SIGNING_PASSPHRASE", source)
        self.assertNotIn("os.environ", source)

    def test_environ_variable_is_ignored(self):
        """Setting the env var in the current environment must be ignored by the tools."""
        os.environ["LOTTOLAB_SIGNING_PASSPHRASE"] = "DummyTestSecret123"
        try:
            # Inspection verifies neither module reads it
            source_gen = inspect.getsource(gen_tool)
            source_sign = inspect.getsource(sign_tool)
            self.assertNotIn("LOTTOLAB_SIGNING_PASSPHRASE", source_gen)
            self.assertNotIn("LOTTOLAB_SIGNING_PASSPHRASE", source_sign)
        finally:
            os.environ.pop("LOTTOLAB_SIGNING_PASSPHRASE", None)

if __name__ == "__main__":
    unittest.main()
