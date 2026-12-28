"""Tests .codex/hooks.json by running its commands on the payloads Codex documents."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from run import slow
from test_agent_gate import BIN, CALC, ENV, Repo, sh

ROOT = os.path.dirname(BIN)
HOOKS = os.path.join(ROOT, ".codex", "hooks.json")
REX = {"hooks": [{
    "type": "command",
    "command": "/bin/sh -c 'rex __internal session-start --agent codex --feature-session-naming=false "
               "2>/dev/null || true'",
    "timeout": 5,
    "statusMessage": "Loading Rex terminal context",
}]}
HANDLER_FIELDS = {"type", "command", "commandWindows", "timeout", "statusMessage", "async", "additionalContextLimit"}
# Matchers for apply_patch may also name Edit or Write.
ALIASES = {"apply_patch": ("apply_patch", "Edit", "Write")}
NARRATED = "\nfunc sub(a, b int) int {\n\t// Now we subtract\n\treturn a - b\n}\n"


def load_hooks():
    with open(HOOKS) as f:
        return json.load(f)["hooks"]


def patch(*lines):
    return "\n".join(("*** Begin Patch",) + lines + ("*** End Patch",)) + "\n"


def update(path, *more):
    return ("*** Update File: " + path,) + more + ("@@", "-a", "+b")


class HooksFileTest(unittest.TestCase):
    def test_keeps_rex_first_and_uses_documented_fields(self):
        hooks = load_hooks()
        self.assertEqual(next(iter(hooks)), "SessionStart")
        self.assertEqual(hooks["SessionStart"][0], REX)
        for event, groups in hooks.items():
            for handler in (h for g in groups for h in g["hooks"]):
                self.assertEqual(handler["type"], "command", event)
                self.assertFalse(handler.get("async"), "%s: async hooks can't block" % event)
                self.assertLessEqual(set(handler), HANDLER_FIELDS, event)

    def test_is_tracked_and_installed(self):
        ignored = subprocess.run(["git", "check-ignore", "-q", "--no-index", ".codex/hooks.json"], cwd=ROOT)
        self.assertEqual(ignored.returncode, 1, ".gitignore ignores .codex/hooks.json")
        home = tempfile.mkdtemp(prefix="codex-hooks-home-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        with open(os.path.join(BIN, "install-home.sh")) as f:
            script = f.read().replace('\nmain "$@"\n', "\ninstall_configs\n")
        code, out, err = sh(["bash", "-c", script], ROOT, env=dict(ENV, HOME=home, HOME_REPO_DIR=ROOT))
        self.assertEqual(code, 0, out + err)
        with open(os.path.join(home, ".codex", "hooks.json")) as got, open(HOOKS) as want:
            self.assertEqual(got.read(), want.read())


class CodexPayloadTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.addCleanup(self.r.cleanup)
        self.home = tempfile.mkdtemp(prefix="codex-hooks-home-")
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        os.symlink(BIN, os.path.join(self.home, "bin"))
        go = json.loads(sh(["go", "env", "-json", "GOCACHE", "GOPATH", "GOMODCACHE"], self.r.dir)[1])
        self.env = dict(ENV, HOME=self.home, **go)

    def fire(self, event, cwd=None, session="s1", **fields):
        """Run event's matching hooks as Codex would. Returns the highest exit code, stdout and stderr."""
        cwd = cwd or self.r.dir
        payload = dict({"session_id": session, "transcript_path": None, "cwd": cwd, "hook_event_name": event,
                        "model": "m", "turn_id": "t1", "permission_mode": "default"}, **fields)
        tool = fields.get("tool_name")
        names = ALIASES.get(tool, (tool,))
        code, out, err = 0, "", ""
        for group in load_hooks().get(event, []):
            matcher = group.get("matcher") or ""
            if tool and matcher not in ("", "*") and not any(re.search(matcher, n) for n in names):
                continue
            for handler in group["hooks"]:
                c, o, e = sh(["/bin/sh", "-c", handler["command"]], cwd, stdin=json.dumps(payload), env=self.env)
                code, out, err = max(code, c), out + o, err + e
        return code, out, err

    def pre(self, tool, command, cwd=None):
        return self.fire("PreToolUse", cwd, tool_name=tool, tool_use_id="c1", tool_input={"command": command})

    def post(self, command, cwd=None):
        return self.fire("PostToolUse", cwd, tool_name="apply_patch", tool_use_id="c1",
                         tool_input={"command": command}, tool_response="Done!")

    def stop(self, active=False, cwd=None, session="s1"):
        return self.fire("Stop", cwd, session, stop_hook_active=active, last_assistant_message="done")

    def test_guard_checks_every_patch_path(self):
        self.r.gate("phase", "green")
        test = "pkg/calc/calc_test.go"
        for name, command in (
                ("update", patch(*update(test))),
                ("add", patch("*** Add File: pkg/calc/new_test.go", "+package calc")),
                ("delete", patch("*** Delete File: " + test)),
                ("absolute", patch(*update(self.r.path(test)))),
                ("second file", patch(*(update("pkg/calc/calc.go") + update(test)))),
                ("move source", patch(*update(test, "*** Move to: pkg/calc/calc.txt"))),
                ("move target", patch(*update("pkg/calc/calc.go", "*** Move to: pkg/calc/moved_test.go"))),
                ("indented header", patch("*** Add File: a.txt", "+a", "  *** Delete File: " + test)),
                ("heredoc", "<<'EOF'\n" + patch(*update(test)) + "EOF\n")):
            with self.subTest(name):
                code, _, err = self.pre("apply_patch", command)
                self.assertEqual(code, 2)
                self.assertIn("green phase", err)
        self.assertEqual(self.pre("apply_patch", patch(*update("calc_test.go")), self.r.path("pkg/calc"))[0], 2)
        self.assertEqual(self.pre("apply_patch", patch(*update(".golangci.yml")))[0], 2)
        added = patch("*** Add File: notes.md", "+*** Update File: " + test)
        self.assertEqual(self.pre("apply_patch", added)[0], 0)
        context = patch("*** Update File: notes.md", "@@", " ctx", "", "  *** Delete File: " + test, "-a", "+b",
                        "*** End of File")
        code, _, err = self.pre("apply_patch", context)
        self.assertEqual(code, 0, err)
        self.r.gate("phase", "red")
        self.assertEqual(self.pre("apply_patch", patch(*update(test)))[0], 0)

    def test_guard_blocks_patches_it_cannot_parse(self):
        for command in (None, "", "not a patch", ["apply_patch"], "*** Begin Patch\n*** Update File: a.txt\n@@\n+b\n",
                        patch("*** Rename File: a.txt", "+b")):
            with self.subTest(command=command):
                self.assertEqual(self.pre("apply_patch", command)[0], 2)

    def test_guard_checks_shell_commands(self):
        self.assertEqual(self.pre("Bash", "echo green > .agent/phase")[0], 2)
        self.assertEqual(self.pre("Bash", "cat .agent/phase")[0], 0)
        self.r.gate("phase", "green")
        test = "pkg/calc/calc_test.go"
        heredoc = "apply_patch <<'EOF'\n%sEOF\n"
        for name, command, want in (
                ("test", heredoc % patch(*update(test)), 2),
                ("gate state", heredoc % patch(*update(".agent/phase")), 2),
                ("second patch", heredoc % patch(*update("a.txt")) + heredoc % patch(*update(test)), 2),
                ("after agent-gate", "agent-gate status\n" + heredoc % patch(*update(test)), 2),
                ("after cd", "cd pkg && cd 'calc' && " + heredoc % patch(*update("testdata/a.txt")), 2),
                ("cd to another repo", "cd / && " + heredoc % patch(*update(test)), 0),
                ("quoted", "applypatch '%s'" % patch(*update(test)).strip(), 2),
                ("no end", "apply_patch <<'EOF'\n*** Begin Patch\n*** Update File: a.txt\nEOF\n", 2),
                ("other file", heredoc % patch(*update("notes.md", "@@", " see " + test)), 0),
                ("search", "grep -n apply_patch " + test, 0)):
            with self.subTest(name):
                code, _, err = self.pre("Bash", command)
                self.assertEqual(code, want, err)

    def test_post_edit_checks_every_patched_go_file(self):
        self.r.append("pkg/calc/calc.go", NARRATED)
        for name, command, cwd in (
                ("second file", patch(*(update("README.md") + update("pkg/calc/calc.go"))), None),
                ("move target", patch(*update("pkg/calc/old.go", "*** Move to: pkg/calc/calc.go")), None),
                ("session in a subdirectory", patch(*update("calc.go")), self.r.path("pkg/calc"))):
            with self.subTest(name):
                code, _, err = self.post(command, cwd)
                self.assertEqual(code, 2)
                self.assertIn("narrates steps", err)
        self.assertEqual(self.post(patch(*update("README.md")))[0], 0)

    @slow
    def test_stop_gates_the_worktree_the_session_patched(self):
        wt = self.r.path(".worktrees/w")
        sh(["git", "worktree", "add", "-q", "-b", "w", wt], self.r.dir)
        calc = os.path.join(wt, "pkg", "calc", "calc.go")
        with open(calc, "w") as f:
            f.write(CALC.replace("a + b", "a - b"))
        self.assertEqual(self.stop(cwd=wt)[0], 0, "the session hasn't edited anything")
        self.assertEqual(self.post(patch(*update(".worktrees/w/pkg/calc/calc.go")))[0], 0)
        code, _, err = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("test failed: TestAdd", err)
        self.assertEqual(self.stop(session="s2")[0], 0, "another session's edits")
        code, out, _ = self.stop(active=True)
        self.assertEqual(code, 0, "Stop already continued this turn once")
        json.loads(out or "{}")
        self.assertEqual(self.stop()[0], 2, "a new turn is gated again")
        with open(calc, "w") as f:
            f.write(CALC)
        code, out, err = self.stop()
        self.assertEqual(code, 0, err)
        json.loads(out or "{}")

    @slow
    def test_stop_gates_a_deleted_go_file(self):
        os.remove(self.r.path("pkg/calc/calc.go"))
        self.post(patch("*** Delete File: pkg/calc/calc.go"))
        self.assertEqual(self.stop()[0], 2)


if __name__ == "__main__":
    unittest.main()
