"""Runs the skills' own test suites and tests how install-home.sh installs skills."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKILLS = os.path.join(ROOT, ".agents", "skills")
DRAW_PYTHON = os.path.expanduser("~/.local/share/draw-skill/venv/bin/python")


class SkillSuitesTest(unittest.TestCase):
    def suite(self, python, *path):
        p = subprocess.run([python, "-B", os.path.join(SKILLS, *path)], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stdout[-3000:])

    def test_write_lint(self):
        self.suite(sys.executable, "write", "scripts", "test_lint.py")

    def test_draw_lint(self):
        self.suite(sys.executable, "draw", "scripts", "test_lint_drawio.py")

    @unittest.skipUnless(os.path.exists(DRAW_PYTHON) and shutil.which("dot"), "draw venv or graphviz not installed")
    def test_draw(self):
        self.suite(DRAW_PYTHON, "draw", "scripts", "test_draw.py")


class InstallSkillsTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="install-skills-")
        self.dest = os.path.join(self.home, ".agents", "skills")
        for name in ("write", "mine"):
            self.put(os.path.join(self.dest, name, "SKILL.md"), "hand-written\n")
        for name in ("write", "draw"):
            self.put(os.path.join(self.home, "repo", ".agents", "skills", name, "SKILL.md"), "repo\n")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def put(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def read(self, *path):
        with open(os.path.join(self.dest, *path)) as f:
            return f.read()

    def install(self, backup):
        with open(os.path.join(ROOT, "bin", "install-home.sh")) as f:
            text = f.read()
        funcs = re.search(r"^CLAUDE_WORKFLOW_SKILLS=.*?^install_skills\(\) \{.*?^\}$", text, re.M | re.S).group(0)
        script = 'set -euo pipefail\nlog() { :; }\nwarn() { echo "$*"; }\n%s\ninstall_skills "$1"\n' % funcs
        env = dict(os.environ, HOME=self.home, REPO_DIR=os.path.join(self.home, "repo"), BACKUP=backup)
        p = subprocess.run(["bash", "-c", script, "bash", self.dest], env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        return p.stdout

    def test_skill_the_manifest_does_not_own_is_kept(self):
        self.put(os.path.join(self.dest, ".home-skills"), "draw\n")
        self.assertIn("this repo didn't install it", self.install("0"))
        self.assertEqual(self.read("write", "SKILL.md"), "hand-written\n")
        self.assertEqual(self.read("draw", "SKILL.md"), "repo\n")
        self.assertEqual(self.read(".home-skills"), "draw\n")

    def test_first_install_backs_up_even_without_backups(self):
        self.install("0")
        self.assertEqual(self.read("write", "SKILL.md"), "repo\n")
        self.assertEqual(self.read("mine", "SKILL.md"), "hand-written\n")
        kept = [os.path.join(d, n) for d, _, ns in os.walk(os.path.join(self.home, ".home-backups")) for n in ns]
        self.assertEqual(len(kept), 1)

    def test_owned_skill_the_repo_dropped_is_removed(self):
        self.put(os.path.join(self.dest, ".home-skills"), "write\ndropped\n")
        self.put(os.path.join(self.dest, "dropped", "SKILL.md"), "old\n")
        self.install("0")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "dropped")))
        self.assertEqual(self.read("mine", "SKILL.md"), "hand-written\n")

    def test_owned_skill_is_updated(self):
        self.put(os.path.join(self.dest, ".home-skills"), "write\n")
        self.install("0")
        self.assertEqual(self.read("write", "SKILL.md"), "repo\n")
        self.assertFalse(os.path.exists(os.path.join(self.home, ".home-backups")))


if __name__ == "__main__":
    unittest.main()
