"""Tests for verify-claims' save hook and --expect."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "verify-claims")
CLAIMS = [{"claim": "c \u2019 \"q\"", "url": "file", "quote": ""}]


class VerifyClaimsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        self.report = os.path.join(self.home, "workplace", "research", "2026-01-01-x")
        os.makedirs(self.report)
        self.raw = os.path.join(self.report, "claims.docs.raw.json")

    def run_tool(self, *args, **kw):
        return subprocess.run([sys.executable, TOOL] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, env=dict(os.environ, HOME=self.home), **kw)

    def hook(self, tool_input):
        p = self.run_tool("hook", input=json.dumps({"tool_input": tool_input}))
        self.assertEqual(p.returncode, 0, p.stderr)

    def files(self):
        return sorted(os.path.join(d, f) for d, _, fs in os.walk(self.home) for f in fs)

    def test_hook_saves_claims_unchanged(self):
        for name in ("claims.docs.raw.json", "claims.docs.gap.raw.json"):
            path = os.path.join(self.report, name)
            self.hook({"claims": CLAIMS, "gaps": [], "save_to": path})
            with open(path) as f:
                self.assertEqual(json.load(f), CLAIMS)
        self.assertEqual(len(self.files()), 2)

    def test_hook_writes_nowhere_else(self):
        outside = os.path.join(self.home, "outside")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.home, "workplace", "research", "link"))
        for path in (os.path.join(outside, "claims.docs.raw.json"),
                     os.path.join(self.report, "..", "..", "..", "outside", "claims.docs.raw.json"),
                     os.path.join(self.home, "workplace", "research", "link", "claims.docs.raw.json"),
                     os.path.join(self.report, "report.md"), os.path.join(self.report, "claims.json"), 7, None):
            self.hook({"claims": CLAIMS, "save_to": path})
        self.hook({"claims": "x", "save_to": self.raw})
        self.hook({"worktree": "/t"})
        self.assertEqual(self.files(), [])

    def test_expect_rejects_the_wrong_count(self):
        self.hook({"claims": CLAIMS, "save_to": self.raw})
        out = os.path.join(self.report, "claims.docs.json")
        self.assertEqual(self.run_tool(self.raw, "--expect", "2", "-o", out).returncode, 2)
        self.assertFalse(os.path.exists(out))
        self.assertEqual(self.run_tool(self.raw, "--expect", "1", "-o", out).returncode, 0)
        self.assertTrue(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
