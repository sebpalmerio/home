"""Tests that docs/bootstrap holds the new-machine prompts and that they match the tools in this repo."""
import os
import re
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Patterns each prompt has to match.
PROMPTS = {
    "agent-eval-calibration.md": (
        r"`agent-history ", r"agent-eval calibrate --labels", r"(?i)\binstalled\b[^.]*\bstop\b|\bstop\b[^.]*\binstalled\b"),
    "write-draw-examples.md": (r"/write ingest", r"WRITE_EXEMPLARS", r"draw\.py"),
}


def read(*path):
    with open(os.path.join(ROOT, *path)) as f:
        return f.read()


class BootstrapDocsTest(unittest.TestCase):
    def test_prompts(self):
        for name, wants in PROMPTS.items():
            with self.subTest(prompt=name):
                path = os.path.join("docs", "bootstrap", name)
                text = " ".join(read(path).split())
                for want in wants:
                    self.assertRegex(text, want)
                self.assertRegex(text, r"(?i)\bstays? on (this|the) machine\b")
                ignored = subprocess.run(["git", "-C", ROOT, "check-ignore", "--no-index", "-q", path]).returncode
                self.assertEqual(ignored, 1, "%s is ignored by .gitignore" % path)

    def test_commands_exist(self):
        history = read("bin", "agent-history")
        for name in PROMPTS:
            with self.subTest(prompt=name):
                text = read("docs", "bootstrap", name)
                for tool in re.findall(r"(?m)(?:^|`)\s*(agent-[a-z]+|style-lint|verify-claims)(?= |`|$)", text):
                    # agent-eval ships separately, and its prompt stops when it isn't installed.
                    self.assertTrue(tool == "agent-eval" or os.path.exists(os.path.join(ROOT, "bin", tool)), tool)
                for command in re.findall(r"(?:^|`)\s*agent-history ([a-z]+)", text, re.M):
                    self.assertIn('add_parser("%s")' % command, history)

    def test_readme_links_the_directory(self):
        self.assertRegex(read("README.md"), r"\]\(docs/bootstrap/?\)")


if __name__ == "__main__":
    unittest.main()
