"""Tests for bin/aws, the AWS CLI wrapper that caches EKS tokens."""
import os
import shutil
import subprocess
import tempfile
import unittest

WRAPPER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "aws")
# Prints a token that names its caller, and counts calls.
FAKE = """#!/bin/bash
echo call >> "$HOME/calls"
echo "token for ${AWS_PROFILE:-}${AWS_ACCESS_KEY_ID:-}${AWS_ACCOUNT_ROLE:-}${AWS_CONTAINER_CREDENTIALS_FULL_URI:-}"
"""


class TokenCacheTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="aws-wrapper-")
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        with open(os.path.join(self.home, "aws"), "w") as f:
            f.write(FAKE)
        os.chmod(os.path.join(self.home, "aws"), 0o755)

    def token(self, **env):
        base = {"HOME": self.home, "PATH": self.home + ":/usr/bin:/bin:/sbin"}
        p = subprocess.run([WRAPPER, "eks", "get-token", "--cluster-name", "c"], env=dict(base, **env),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.strip()

    def test_tokens_are_cached_per_identity(self):
        for name, first, second in (("profile", "admin", "readonly"), ("access key", "AKIA1", "AKIA2"),
                                    ("role", "Admin", "ReadOnly")):
            key = {"profile": "AWS_PROFILE", "access key": "AWS_ACCESS_KEY_ID", "role": "AWS_ACCOUNT_ROLE"}[name]
            with self.subTest(name):
                for value in (first, second, first):
                    self.assertEqual(self.token(**{key: value}), "token for " + value)
        for uri in ("http://127.0.0.1/a", "http://127.0.0.1/b"):
            self.assertEqual(self.token(AWS_CONTAINER_CREDENTIALS_FULL_URI=uri), "token for " + uri)
        with open(os.path.join(self.home, "calls")) as f:
            self.assertEqual(len(f.readlines()), 8)
        for name in os.listdir(os.path.join(self.home, ".cache", "home-auth")):
            self.assertNotIn("AKIA", name)


if __name__ == "__main__":
    unittest.main()
