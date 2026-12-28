"""Tests that both CLIs get the gopls MCP server and that the agents are told to use it."""
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(*path):
    with open(os.path.join(*path)) as f:
        return f.read()


class CodexConfigTest(unittest.TestCase):
    def test_gopls_table(self):
        text = read(ROOT, ".codex", "config.toml")
        table = re.search(r"^\[mcp_servers\.gopls\]\n((?:(?!\[).*\n?)*)", text, re.M)
        self.assertIsNotNone(table, "no [mcp_servers.gopls] table")
        self.assertRegex(table.group(1), r'(?m)^command = "gopls"$')
        self.assertRegex(table.group(1), r'(?m)^args = \["mcp"\]$')

    @unittest.skipUnless(tomllib, "tomllib needs Python 3.11")
    def test_parses_with_gopls(self):
        gopls = tomllib.loads(read(ROOT, ".codex", "config.toml")).get("mcp_servers", {}).get("gopls", {})
        self.assertEqual((gopls.get("command"), gopls.get("args")), ("gopls", ["mcp"]))


class ClaudeInstallTest(unittest.TestCase):
    """Claude Code reads user-scoped MCP servers from ~/.claude.json, which also holds its own state."""

    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="install-mcp-")
        self.config = os.path.join(self.home, ".claude.json")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def install(self):
        script, n = re.subn(r'^main "\$@"$', "install_configs", read(ROOT, "bin", "install-home.sh"), flags=re.M)
        self.assertEqual(n, 1, "can't run install_configs alone")
        env = dict(os.environ, HOME=self.home, HOME_REPO_DIR=ROOT, HOME_INSTALL_BACKUP="0")
        env.pop("CLAUDE_CONFIG_DIR", None)
        p = subprocess.run(["bash", "-c", script], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertTrue(os.path.exists(self.config), "installer didn't write ~/.claude.json")
        return json.loads(read(self.config))

    def assert_gopls(self, config):
        gopls = config.get("mcpServers", {}).get("gopls", {})
        self.assertEqual((gopls.get("command"), gopls.get("args")), ("gopls", ["mcp"]))

    def test_fresh_home(self):
        self.assert_gopls(self.install())

    def test_gopls_tools_are_allowed(self):
        self.install()
        settings = json.loads(read(self.home, ".claude", "settings.json"))
        self.assertIn("mcp__gopls__*", settings["permissions"]["allow"])

    def test_existing_state_is_kept(self):
        mine = {"type": "stdio", "command": "mine", "args": []}
        shipped = json.loads(read(ROOT, ".claude", ".mcp.json"))["mcpServers"]
        name = next(n for n in shipped if n != "gopls")
        customized = {"type": "stdio", "command": "/custom/server", "args": []}
        with open(self.config, "w") as f:
            json.dump({"numStartups": 3, "mcpServers": {"mine": mine, name: customized}}, f)
        os.chmod(self.config, 0o600)
        config = self.install()
        self.assert_gopls(config)
        self.assertEqual(config["numStartups"], 3)
        self.assertEqual(config["mcpServers"]["mine"], mine)
        self.assertEqual(config["mcpServers"][name], customized)
        self.assertEqual(stat.S_IMODE(os.stat(self.config).st_mode), 0o600)


class AgentToolsTest(unittest.TestCase):
    def test_agents_use_gopls_before_grep(self):
        for name in ("implementer", "reviewer", "verifier"):
            with self.subTest(agent=name):
                _, front, body = read(ROOT, ".claude", "agents", name + ".md").split("---\n", 2)
                tools = re.search(r"^tools: (.*)$", front, re.M).group(1).split(", ")
                self.assertTrue([t for t in tools if t.startswith("mcp__gopls")], "tools: leaves out the gopls server")
                self.assertRegex(body, r"(?is)gopls.{0,200}\bbefore\b.{0,60}\bgrep")


if __name__ == "__main__":
    unittest.main()
