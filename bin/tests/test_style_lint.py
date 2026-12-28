"""Tests for style-lint and the agent-guard check that runs it on commit and PR messages."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.join(BIN, "style-lint")
GUARD = os.path.join(BIN, "agent-guard")

TRAILER = "Co-Authored-By: A <a@example.com>\n"


def run(args, stdin, **kw):
    p = subprocess.run([sys.executable] + args, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, **kw)
    return p.returncode, p.stdout, p.stderr


def bullets(n):
    return "- one change\n" * n


class LintTest(unittest.TestCase):
    def test_clean_text_passes(self):
        for kind, text in (
                ("prose", "Plain text. Two sentences.\n"),
                ("prose", "Run `a; b` first.\n\n```sh\na; b\n```\n\nSee https://example.com/a;b and R&amp;D.\n"),
                ("commit", "f" * 72 + "\n"),
                ("commit", "fix: keep trailers\n\n" + TRAILER),
                ("commit", "fix: a\n\nReview: https://example.com/1\nTicket: ABC-123\nBug: P123\nCloses: #12\n"),
                ("commit", "fix: a\n\nRefs: org/repo#12\nFixes: 1a2b3c4d5e6f (\"old\")\nCc: A <a@example.com>\n"),
                ("pr", bullets(8)),
                ("pr", "Adds a thing.\n\n" + "- one change\n\n" * 7),
                ("review", "one here. two here. three here. four here\n"),
                ("review", "use this instead\n\n```go\n" + "x. y. z.\n" * 5 + "```\n")):
            code, out, err = run([LINT, "--kind", kind], text)
            self.assertEqual((code, out), (0, ""), (kind, text, err))

    def test_each_violation_is_one_line(self):
        for kind, text, wants in (
                ("prose", "It works; it is fast.\n", ["semicolon"]),
                ("prose", "One; two.\n\nThree; four.\n", ["semicolon", "semicolon"]),
                ("prose", "```\na; b\n```\nIt works; it is fast.\n", ["semicolon"]),
                ("prose", "The remaining problem is to pick one.\n", ["remaining problem is to"]),
                ("prose", "This design accepts that cost.\n", ["this design accepts"]),
                ("prose", "It behaves as follows:\n", ["as follows"]),
                ("prose", "The next two sections walk through setup.\n", ["sections walk through"]),
                ("commit", "f" * 73 + "\n", ["subject"]),
                ("commit", "fix: a\n\nThis explains why.\n", ["body"]),
                ("commit", "fix: a\n\nThis explains why.\n\n" + TRAILER, ["body"]),
                ("commit", "fix: a; b\n\nThis explains why.\n", ["semicolon", "body"]),
                ("commit", "fix: a\n\nBug: the old code raced.\n", ["body"]),
                ("pr", bullets(9), ["lines"]),
                ("pr", "word " * 400 + "\n", ["words"]),
                ("review", "one here. two here. three here. four here. five here\n", ["sentences"])):
            code, out, err = run([LINT, "--kind", kind], text)
            self.assertEqual(code, 1, (kind, text, out, err))
            lines = out.lower().splitlines()
            self.assertEqual(len(lines), len(wants), (text, out))
            for want in wants:
                self.assertTrue(any(want in line for line in lines), (want, out))

    def test_reads_a_file_and_defaults_to_prose(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md") as f:
            f.write(bullets(20) + "It works; it is fast.\n")
            f.flush()
            code, out, err = run([LINT, f.name], "")
        self.assertEqual(code, 1, err)
        self.assertEqual(len(out.splitlines()), 1, out)
        self.assertIn("semicolon", out.lower())


class GuardMessageTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="style-guard-")
        self.repo = os.path.join(self.home, "repo")
        os.makedirs(os.path.join(self.home, ".claude"))
        os.makedirs(os.path.join(self.repo, "msgs"))
        for name, text in (("bad.txt", "Works; fast.\n"), ("good.txt", "fix: one thing\n"),
                           ("msgs/good.txt", "fix: one thing\n")):
            with open(os.path.join(self.repo, name), "w") as f:
                f.write(text)

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def guard(self, cmd, cwd=None):
        env = dict(os.environ, HOME=self.home)
        env.pop("AGENT_HOOKS_OFF", None)
        payload = {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd or self.repo}
        code, _, err = run([GUARD], json.dumps(payload), env=env)
        return code, err

    def config(self, text):
        with open(os.path.join(self.home, ".claude", "style-lint.local.json"), "w") as f:
            f.write(text)

    def assert_blocked(self, cmd, want, **kw):
        code, err = self.guard(cmd, **kw)
        self.assertEqual(code, 2, (cmd, err))
        self.assertIn(want, err.lower(), cmd)

    def test_blocks_bad_messages(self):
        for cmd, want in (
                ('git commit -m "fix: a; b"', "semicolon"),
                ("git commit -am 'fix: a; b'", "semicolon"),
                ("git commit -m'fix: a; b'", "semicolon"),
                ('git commit --message="fix: a; b"', "semicolon"),
                ('git commit -m "fix: a" -m "This explains why."', "body"),
                ('git commit -m "fix: a" -m "Why: the old code raced."', "body"),
                ("git commit -m \"$(cat <<'EOF'\nfix: a\n\nThis explains why.\nEOF\n)\"", "body"),
                ("git commit -F - <<'EOF'\nfix: a\n\nThis explains why.\nEOF", "body"),
                ("git commit -F bad.txt", "semicolon"),
                ("git commit --file=bad.txt", "semicolon"),
                ("git add x && git commit -m 'fix: a; b'", "semicolon"),
                ("git add x\ngit commit -m 'fix: a; b'", "semicolon"),
                ("git add x && \\\n  git commit -m 'fix: a; b'", "semicolon"),
                ("git commit -m \\\n  'fix: a; b'", "semicolon"),
                ("GIT_EDITOR=true git -c a.b=c commit -m 'fix: a; b'", "semicolon"),
                ('gh pr create --title t --body "Works; fast."', "semicolon"),
                ('gh pr create --title t -b "Works; fast."', "semicolon"),
                ("gh pr edit 12 --body-file bad.txt", "semicolon"),
                ("gh pr edit 12 -F bad.txt", "semicolon"),
                ('gh pr edit 12 --body "$(cat bad.txt)"', "semicolon"),
                ("gh pr create --title t --body '%s'" % bullets(9), "lines")):
            self.assert_blocked(cmd, want)

    def test_message_files_resolve_from_the_command_directory(self):
        for cmd in ("git -C repo commit -F bad.txt", "cd repo && git commit -F bad.txt"):
            self.assert_blocked(cmd, "semicolon", cwd=self.home)

    def test_blocks_messages_it_cannot_read(self):
        for cmd in ("git commit -F missing.txt", 'git commit -m "$MSG"', 'gh pr create --body "$(make-body)"',
                    "echo 'fix: a; b' > good.txt && git commit -F good.txt",
                    "echo 'fix: a; b' | tee good.txt && git commit -F good.txt",
                    "cp bad.txt good.txt && git commit -F good.txt",
                    "mv bad.txt good.txt && git commit -F good.txt",
                    "cp new/good.txt . && git commit -F good.txt",
                    "mv new/good.txt . && git commit -F good.txt",
                    "cp -t . new/good.txt && git commit -F good.txt",
                    "cp new/*.txt . && git commit -F good.txt",
                    "SRC=new/good.txt; mv $SRC . && git commit -F good.txt",
                    "for f in new/*; do cp \"$f\" .; done && git commit -F good.txt",
                    "cp -r new/. . && git commit -F good.txt",
                    "cp -R new/ . && git commit -F good.txt",
                    "cp -r new/msgs . && git commit -F msgs/good.txt",
                    "mv good.txt old.txt && git commit -F good.txt",
                    "cp --target-directory=. new/good.txt && git commit -F good.txt"):
            self.assert_blocked(cmd, "message")

    def test_allows_good_messages_and_other_commands(self):
        for cmd in ("git commit -m 'fix: one thing'",
                    "git commit -m 'fix: keep $HOME literal'",
                    "git commit -m \"$(cat <<'EOF'\nfix: one thing\n\n%sEOF\n)\"" % TRAILER,
                    "git commit -F good.txt",
                    "git commit -F good.txt && mv good.txt old.txt",
                    "cp good.txt backup.txt && git commit -F good.txt",
                    "cp new/other.txt . && git commit -F good.txt",
                    "cp *.txt backup/ && git commit -F good.txt",
                    "git commit -m 'fix: one thing' -m 'Fixes: #12'",
                    "git commit --amend --no-edit",
                    "git commit -m 'fix: one thing'; git status",
                    "gh pr create --fill",
                    "gh pr create --title t --body 'Adds one thing.'",
                    "gh pr view 12",
                    "git log --grep 'a; b'",
                    "echo 'git commit -m \"a; b\"'"):
            code, err = self.guard(cmd)
            self.assertEqual(code, 0, (cmd, err))

    def test_local_config_adds_commands(self):
        cmds = ("acme-review create --summary 'Works; fast.'", "acme-review create --summary-file bad.txt")
        for cmd in cmds:
            self.assertEqual(self.guard(cmd)[0], 0, cmd)
        self.config(json.dumps({"commands": [{"command": "acme-review create", "kind": "review",
                                              "message_flags": ["--summary"], "file_flags": ["--summary-file"]}]}))
        for cmd in cmds + ("git commit -m 'fix: a; b'",):
            self.assert_blocked(cmd, "semicolon")
        self.assert_blocked("acme-review create --summary 'a b. c d. e f. g h. i j'", "sentences")
        self.assertEqual(self.guard("acme-review list --summary 'Works; fast.'")[0], 0)

    def test_broken_local_config_blocks(self):
        self.config("{")
        self.assert_blocked("git commit -m 'fix: one thing'", "style-lint.local.json")


if __name__ == "__main__":
    unittest.main()
