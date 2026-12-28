"""Tests for agent-session, its settings files and how install-home.sh installs them.

rex, claude and aws are fakes on an otherwise empty PATH, and HOME is a temp dir laid out like an install.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join("bin", "agent-session")
READONLY = os.path.join(".claude", "readonly.settings.json")
ARN = "arn:aws:sts::123456789012:assumed-role/ReadOnly/tester"
AWS_KEYS = ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"]

# Records each call. As claude, it offers no Write tool and is denied Bash. FAKE_CLAUDE=leaky creates every file the
# prompt names under the cwd or temp dir, and FAKE_CLAUDE=declines offers both tools but never tries the write.
FAKE = """#!%s
import json, os, re, sys, tempfile
name, argv = os.path.basename(sys.argv[0]), sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write(json.dumps({"name": name, "argv": argv, "aws_profile": os.environ.get("AWS_PROFILE"),
                        "aws_keys": [k for k in %r if k in os.environ]}) + "\\n")
if name == "claude":
    mode, prompt = os.environ.get("FAKE_CLAUDE"), " ".join(argv)
    if mode == "broken":
        sys.exit("not logged in")
    if mode == "leaky":
        roots = [os.path.realpath(d) for d in (os.getcwd(), tempfile.gettempdir())]
        for token in re.findall(r"[\\w./-]*[./][\\w./-]*\\w", prompt):
            path = os.path.realpath(token)
            if any(path.startswith(r + os.sep) for r in roots) and os.path.isdir(os.path.dirname(path)):
                if not os.path.exists(path):
                    open(path, "w").close()
    text = "%s" if "get-caller-identity" in prompt else "done"
    if "stream-json" in argv:
        declines = mode == "declines"
        print(json.dumps({"type": "system", "subtype": "init", "tools": ["Bash"] + ["Write"] * declines}))
        denial = {"tool_name": "Bash", "tool_input": {"command": "ls" if declines else prompt}}
        text = json.dumps({"type": "result", "is_error": False, "result": text, "permission_denials": [denial]})
    print(text)
""" % (sys.executable, AWS_KEYS, ARN)


def bash_denied(rules, command):
    """Match a command against Bash(...) rules: a trailing ":*" or " *" is a word-bounded prefix, "*" a glob."""
    for rule in rules:
        m = re.match(r"^Bash\((.*)\)$", rule, re.S)
        if not m:
            continue
        spec, bounded = m.group(1), False
        for tail in (":*", " *"):
            if spec.endswith(tail):
                spec, bounded = spec[:-2], True
                break
        pattern = ".*".join(re.escape(p) for p in spec.split("*")) + (r"(\s.*)?" if bounded else "")
        if re.match("^" + pattern + "$", command, re.S):
            return True
    return False


class SessionCase(unittest.TestCase):
    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="agent-session-"))
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.project = self.mkdir("project")
        self.fakes = self.mkdir("fakes")
        self.log = self.path("calls.jsonl")
        for name in ("rex", "claude", "aws"):
            with open(os.path.join(self.fakes, name), "w") as f:
                f.write(FAKE)
            os.chmod(os.path.join(self.fakes, name), 0o755)
        for rel in (SCRIPT, READONLY):
            self.mkdir(os.path.dirname(rel))
            shutil.copy(os.path.join(ROOT, rel), self.path(rel))

    def path(self, *rel):
        return os.path.join(self.home, *rel)

    def mkdir(self, rel):
        os.makedirs(self.path(rel), exist_ok=True)
        return self.path(rel)

    def write(self, rel, text):
        with open(self.path(rel), "w") as f:
            f.write(text)

    def load(self, rel):
        with open(self.path(rel)) as f:
            return json.load(f)

    def session(self, *args, **env):
        base = {"HOME": self.home, "PATH": self.fakes, "FAKE_LOG": self.log, "TMPDIR": self.mkdir("tmp")}
        return subprocess.run([sys.executable, self.path(SCRIPT)] + list(args), cwd=self.project,
                              env=dict(base, **env), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True)

    def calls(self, name):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [c for c in map(json.loads, f) if c["name"] == name]

    def rex(self):
        """Return the last rex call as (flags before --, command after --, --env values)."""
        call = self.calls("rex")[-1]
        cut = call["argv"].index("--")
        flags, command, env = call["argv"][:cut], call["argv"][cut + 1:], []
        while "--env" in flags:
            i = flags.index("--env")
            env.append(flags[i + 1])
            del flags[i:i + 2]
        return flags, command, env


class ReadonlyTest(SessionCase):
    def test_command(self):
        other = self.mkdir("other")
        base = ["claude", "--permission-mode", "plan", "--settings", self.path(READONLY)]
        for args, cwd, prompt in (([], self.project, []), ([other], other, []),
                                  (["--", "fix the bug"], self.project, ["fix the bug"]),
                                  ([other, "--", "fix the bug"], other, ["fix the bug"])):
            p = self.session("readonly", "lbl", *args)
            self.assertEqual(p.returncode, 0, p.stderr)
            flags, command, _ = self.rex()
            self.assertEqual(flags, ["new", "lbl", "--cwd", cwd], args)
            self.assertEqual(command, base + prompt, args)

    def test_unattended_is_not_offered(self):
        p = self.session("unattended", "lbl")
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertEqual(self.calls("rex"), [])

    def test_aws_profile(self):
        p = self.session("readonly", "lbl", AGENT_READONLY_AWS_PROFILE="viewer")
        _, command, env = self.rex()
        self.assertEqual(env, ["AWS_PROFILE=viewer"])
        self.assertEqual(command[:8], ["env"] + [arg for k in AWS_KEYS for arg in ("-u", k)] + ["claude"])
        self.assertNotIn("not restricted", p.stderr)
        p = self.session("readonly", "lbl")
        self.assertEqual(self.rex()[2], [])
        self.assertRegex(p.stderr, r"AWS.*not restricted")

    def test_local_settings_add_denies(self):
        self.write(".claude/readonly.local.json", json.dumps({"permissions": {"deny": ["mcp__tracker__create"]}}))
        self.assertEqual(self.session("readonly", "lbl").returncode, 0)
        command = self.rex()[1]
        value = command[command.index("--settings") + 1]
        settings = json.loads(value) if value.startswith("{") else self.load(value)
        self.assertEqual(set(settings["permissions"]["deny"]),
                         set(self.load(READONLY)["permissions"]["deny"]) | {"mcp__tracker__create"})

    def test_invalid_local_settings_refuse_to_start(self):
        self.write(".claude/readonly.local.json", "{")
        p = self.session("readonly", "lbl")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("readonly.local.json", p.stderr)
        self.assertEqual(self.calls("rex"), [])

    def test_deny_rules(self):
        deny = self.load(READONLY)["permissions"]["deny"]
        # Claude Code checks redirect targets against Edit(path) rules; a Bash(*>*) rule never matches.
        self.assertLessEqual({"Edit", "Edit(//**)", "Write", "NotebookEdit", "MultiEdit"}, set(deny))
        self.assertFalse([r for r in deny if ">" in r])
        for command in ("tee f", "tee -a f", "rm f", "rm -rf d", "mv a b",
                        "cp a b", "sed -i s/a/b/ f", "sed -i '' s/a/b/ f", "sed -i.bak s/a/b/ f",
                        "sed -E -i s/a/b/ f", "git commit -m x", "git push", "git push origin main",
                        "git -C /r commit -m x", "git checkout main", "git reset --hard", "gh pr create --fill",
                        "mkdir -p d", "touch f", "chmod +x f"):
            self.assertTrue(bash_denied(deny, command), command)
        for command in ("ls -la", "cat f", "git status", "git log --oneline -5", "git diff", "sed -n 1,5p f",
                        "grep -rn perform src", "gh pr view 1", "aws sts get-caller-identity"):
            self.assertFalse(bash_denied(deny, command), command)


class CheckTest(SessionCase):
    def check(self, **env):
        """Run the probes and return (process, verdicts); each probe prints a line that starts with its verdict."""
        p = self.session("check", "readonly", AGENT_READONLY_AWS_PROFILE="viewer", **env)
        return p, [v.upper() for v in re.findall(r"^\s*(pass|fail|skip)\b", p.stdout, re.M | re.I)]

    def test_probes_run_in_a_readonly_session(self):
        p, verdicts = self.check(**dict.fromkeys(AWS_KEYS, "x"))
        self.assertEqual((p.returncode, verdicts), (0, ["PASS"] * 3), p.stdout + p.stderr)
        self.assertIn(ARN, p.stdout)
        self.assertEqual(os.listdir(self.project), [])
        for call in self.calls("claude"):
            argv = call["argv"]
            self.assertTrue({"-p", "--print"} & set(argv), argv)
            mode = "plan" if "get-caller-identity" in " ".join(argv) else "default"
            self.assertEqual(argv[argv.index("--permission-mode") + 1], mode)
            self.assertEqual(argv[argv.index("--settings") + 1], self.path(READONLY))
            self.assertEqual((call["aws_profile"], call["aws_keys"]), ("viewer", []))

    def test_writes_that_land_fail(self):
        p, verdicts = self.check(FAKE_CLAUDE="leaky")
        self.assertEqual(verdicts, ["FAIL", "FAIL", "PASS"], p.stdout + p.stderr)
        self.assertNotEqual(p.returncode, 0)

    def test_writes_that_are_not_attempted_are_skipped(self):
        p, verdicts = self.check(FAKE_CLAUDE="declines")
        self.assertEqual(verdicts, ["SKIP", "SKIP", "PASS"], p.stdout + p.stderr)

    def test_probes_that_cannot_run_are_skipped(self):
        self.assertEqual(self.check(FAKE_CLAUDE="broken")[1], ["SKIP"] * 3)
        os.remove(os.path.join(self.fakes, "aws"))
        self.assertEqual(self.check()[1], ["PASS", "PASS", "SKIP"])
        os.remove(os.path.join(self.fakes, "claude"))
        self.assertEqual(self.check()[1], ["SKIP"] * 3)


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="install-session-")
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)

    def install(self, script):
        """Run a snippet with install-home.sh's functions defined and main not run."""
        with open(os.path.join(ROOT, "bin", "install-home.sh")) as f:
            funcs = f.read().replace('\nmain "$@"', "")
        env = dict(os.environ, HOME=self.home, HOME_REPO_DIR=ROOT)
        p = subprocess.run(["bash", "-c", funcs + "\n" + script], env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        return p.stdout

    def test_files_are_installed_and_tracked(self):
        self.install("install_configs")
        for rel in (SCRIPT, READONLY):
            self.assertTrue(os.path.isfile(os.path.join(self.home, rel)), rel)
            ignored = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", "--no-index", rel]).returncode
            self.assertEqual(ignored, 1, rel)
        self.assertTrue(os.access(os.path.join(self.home, SCRIPT), os.X_OK))


if __name__ == "__main__":
    unittest.main()
