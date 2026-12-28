"""Tests for which tools install-home.sh installs and how it treats machine-local instructions."""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CLAUDE, CODEX = "@anthropic-ai/claude-code", "@openai/codex"


def read(*path):
    with open(os.path.join(*path)) as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def manifest():
    """Return the Brewfile without its comments."""
    return re.sub(r"(?m)#.*$", "", read(ROOT, "Brewfile"))


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="install-home-")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def run_installer(self, end, **env):
        """Run install-home.sh with its last line, which calls main, replaced by end."""
        script, n = re.subn(r'^main "\$@"$', lambda _: end, read(ROOT, "bin", "install-home.sh"), flags=re.M)
        self.assertEqual(n, 1, "can't replace the call to main")
        env = dict(os.environ, HOME=self.home, HOME_REPO_DIR=ROOT, HOME_INSTALL_BACKUP="1", **env)
        p = subprocess.run(["bash", "-c", script], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stdout)


class ToolsTest(InstallerTest):
    """Runs main with every external tool stubbed, and reads the commands the stubs logged."""

    # The prerequisites step puts both CLIs on PATH, so a check made after it sees them.
    MAIN = """
install_platform_prereqs() { PATH="$LATE:$PATH"; }
resolve_repo_dir() { :; }
install_configs() { :; }
install_zsh_plugins() { :; }
install_vscode_extensions() { :; }
main
"""

    def commands(self, os_name, on_path=()):
        work = tempfile.mkdtemp(dir=self.home)
        log = os.path.join(work, "log")
        write(log, "")
        stubs = {name: 'echo "%s $*" >> "%s"' % (name, log) for name in ("npm", "go", "brew")}
        stubs.update(dict.fromkeys(("starship", "kubectl", "gh", "aws", "session-manager-plugin", "awscurl"), ":"))
        stubs.update(dict.fromkeys(("curl", "sudo"), "exit 1"), uname="echo " + os_name, **dict.fromkeys(on_path, ":"))
        for directory, scripts in (("bin", stubs), ("late", {"claude": ":", "codex": ":"})):
            for name, body in scripts.items():
                path = os.path.join(work, directory, name)
                write(path, "#!/bin/sh\n%s\n" % body)
                os.chmod(path, 0o755)
        self.run_installer(self.MAIN, LATE=os.path.join(work, "late"),
                           PATH=os.path.join(work, "bin") + ":/usr/bin:/bin")
        return read(log).splitlines()

    def test_agent_clis_on_path_are_not_installed(self):
        for package in (CLAUDE, CODEX):
            self.assertNotIn(package, manifest())
        for os_name in ("Darwin", "Linux"):
            for on_path, want in (((), {CLAUDE, CODEX}), (("claude",), {CODEX}), (("codex",), {CLAUDE}),
                                  (("claude", "codex"), set())):
                with self.subTest(os=os_name, on_path=on_path):
                    npm = "\n".join(c for c in self.commands(os_name, on_path) if c.startswith("npm install "))
                    self.assertEqual({p for p in (CLAUDE, CODEX) if p in npm}, want, npm)

    def test_go_tools_are_pinned(self):
        for tool in ("gremlins", "crdify"):
            self.assertNotIn(tool, manifest())
        text = read(ROOT, "bin", "install-home.sh")
        for version in ("v0.10.2", "v0.6.0"):
            self.assertEqual(text.count(version), 1, version)
        for os_name in ("Darwin", "Linux"):
            with self.subTest(os=os_name):
                got = sorted(c for c in self.commands(os_name) if re.match(r"go install .*(gremlins|crdify)", c))
                self.assertEqual(got, ["go install github.com/go-gremlins/gremlins/cmd/gremlins@v0.10.2",
                                       "go install sigs.k8s.io/crdify@v0.6.0"])


class LocalInstructionsTest(InstallerTest):
    def setUp(self):
        super().setUp()
        self.agents = os.path.join(self.home, ".codex", "AGENTS.md")
        self.locals = [os.path.join(self.home, *p) for p in ((".codex", "AGENTS.local.md"), (".claude", "CLAUDE.local.md"))]
        self.repo_text = read(ROOT, ".codex", "AGENTS.md")

    def install(self):
        self.run_installer("install_configs")

    def backups(self):
        return [p for f in [self.agents] + self.locals for p in glob.glob(f + ".bak.*")]

    def test_local_codex_text_follows_the_repo_text_once(self):
        for path in self.locals:
            write(path, "LOCAL RULE\n")
        for _ in range(2):
            self.install()
            text = read(self.agents)
            self.assertTrue(text.startswith(self.repo_text))
            self.assertEqual(text[len(self.repo_text):].strip(), "LOCAL RULE")
            self.assertEqual([read(p) for p in self.locals], ["LOCAL RULE\n"] * 2)
            self.assertEqual(self.backups(), [])
        write(self.locals[0], "CHANGED\n")
        self.install()
        self.assertEqual(read(self.agents)[len(self.repo_text):].strip(), "CHANGED")

    def test_second_run_does_not_rewrite_agents_md(self):
        write(self.locals[0], "LOCAL RULE\n")
        self.install()
        before = os.stat(self.agents)
        self.install()
        after = os.stat(self.agents)
        self.assertIn("LOCAL RULE", read(self.agents))
        self.assertEqual((before.st_ino, before.st_mtime_ns), (after.st_ino, after.st_mtime_ns))

    def test_local_files_are_optional_and_never_committed(self):
        self.install()
        self.assertEqual(read(self.agents), self.repo_text)
        self.assertEqual([p for p in self.locals if os.path.exists(p)], [])
        self.assertRegex(read(self.home, ".claude", "CLAUDE.md"), r"(?m)^(- )?@~/\.claude/CLAUDE\.local\.md$")
        readme = read(ROOT, "README.md")
        for path in (".claude/CLAUDE.local.md", ".codex/AGENTS.local.md"):
            self.assertIn("~/" + path, readme)
            self.assertEqual(subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", path]).returncode, 0, path)


class RexConfigTest(InstallerTest):
    def test_key_bindings_are_installed(self):
        self.run_installer("install_configs")
        self.assertEqual(read(self.home, ".config", "rex", "init.lua"), read(ROOT, ".config", "rex", "init.lua"))


if __name__ == "__main__":
    unittest.main()
