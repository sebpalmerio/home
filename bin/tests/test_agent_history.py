"""Tests for agent-history against fixture transcripts in a temp HOME.

Run: python3 -m unittest discover -s bin/tests -v
"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = os.path.join(BIN, "agent-history")
REPO = os.path.dirname(BIN)

CLAUDE_ID = "sess-claude-1"
CODEX_ID = "019a0000-aaaa-7bbb-8ccc-000000000001"


def jsonl(records):
    return "".join(json.dumps(r) + "\n" for r in records)


def claude_user(text, ts):
    return {"type": "user", "sessionId": CLAUDE_ID, "cwd": "/work/alpha", "gitBranch": "feat/frob",
            "timestamp": ts, "message": {"role": "user", "content": text}}


CLAUDE = [
    {"type": "permission-mode", "permissionMode": "default", "sessionId": CLAUDE_ID},
    claude_user("please fix the frobnicator widget, quokka, see CR-123456", "2026-11-03T10:00:00.000Z"),
    {"type": "assistant", "sessionId": CLAUDE_ID, "cwd": "/work/alpha", "timestamp": "2026-11-03T10:01:00.000Z",
     "message": {"role": "assistant", "content": [
         {"type": "text", "text": "Opened PR #77 for this."},
         {"type": "tool_use", "id": "toolu_1", "name": "Workflow", "input": {"name": "ship", "args": "x"}}]}},
    {"type": "user", "sessionId": CLAUDE_ID, "cwd": "/work/alpha", "timestamp": "2026-11-03T10:02:00.000Z",
     "message": {"role": "user", "content": [
         {"type": "tool_result", "tool_use_id": "toolu_1",
          "content": "Workflow launched. secrettoolresult https://github.com/acme/widgets/pull/42"}]},
     "toolUseResult": {"status": "async_launched", "workflowName": "ship", "runId": "wf_aaa111"}},
    dict(claude_user("now add tests for the gizmo", "2026-11-03T11:00:00.000Z"), origin={"kind": "human"}),
    dict(claude_user([{"type": "text", "text": "skillbodyonly https://skill.example/doc"}], "2026-11-03T11:01:00.000Z"),
         isMeta=True),
    dict(claude_user("<task-notification>notifonly</task-notification>", "2026-11-03T11:02:00.000Z"),
         origin={"kind": "task-notification"}),
    dict(claude_user("compactonly summary", "2026-11-03T11:03:00.000Z"), isCompactSummary=True),
]


def codex_item(ts, **payload):
    return {"type": "response_item", "timestamp": ts, "payload": payload}


def codex_user(text, ts):
    return codex_item(ts, type="message", role="user", content=[{"type": "input_text", "text": text}])


CODEX = [
    {"type": "session_meta", "timestamp": "2026-12-01T09:00:00.000Z",
     "payload": {"id": CODEX_ID, "timestamp": "2026-12-01T09:00:00.000Z", "cwd": "/work/beta",
                 "git": {"branch": "main"}}},
    codex_user("refactor the zebra parser, quokka", "2026-12-01T09:00:05.000Z"),
    {"type": "event_msg", "timestamp": "2026-12-01T09:00:05.000Z",
     "payload": {"type": "user_message", "message": "refactor the zebra parser, quokka"}},
    {"type": "event_msg", "timestamp": "2026-12-01T09:05:00.000Z",
     "payload": {"type": "agent_message", "message": "done"}},
]

CODEX_ITEMS = [
    {"type": "session_meta", "timestamp": "2026-12-02T09:00:00.000Z",
     "payload": {"id": "cx-items", "session_id": "cx-items", "cwd": "/work/beta"}},
    codex_user("# AGENTS.md instructions\nagentsmdonly", "2026-12-02T09:00:01.000Z"),
    codex_user("<environment_context>envonly</environment_context>", "2026-12-02T09:00:01.000Z"),
    codex_user("repair the pelican", "2026-12-02T09:00:02.000Z"),
    codex_item("2026-12-02T09:00:03.000Z", type="function_call_output", call_id="c1",
               output="stringoutputonly https://github.com/acme/widgets/pull/51"),
    codex_item("2026-12-02T09:00:04.000Z", type="custom_tool_call_output", call_id="c2",
               output=[{"type": "input_text", "text": "https://github.com/acme/widgets/pull/52"}]),
    codex_item("2026-12-02T09:00:05.000Z", type="message", role="assistant",
               content=[{"type": "output_text", "text": "Opened #53"}]),
]


class History(object):
    def __init__(self):
        self.home = os.path.realpath(tempfile.mkdtemp(prefix="agent-history-"))
        proj = os.path.join(self.home, ".claude/projects/-work-alpha")
        self.claude = self.write(os.path.join(proj, CLAUDE_ID + ".jsonl"), jsonl(CLAUDE))
        self.write(os.path.join(proj, CLAUDE_ID, "workflows/wf_aaa111.json"),
                   json.dumps({"runId": "wf_aaa111", "workflowName": "ship", "timestamp": "2026-11-03T10:02:00.000Z"}))
        self.write(os.path.join(proj, CLAUDE_ID, "workflows/wf_bbb222.json"),
                   json.dumps({"runId": "wf_bbb222", "workflowName": "review", "timestamp": "2026-11-03T10:30:00.000Z"}))
        self.write(os.path.join(proj, CLAUDE_ID, "subagents/agent-a1.jsonl"),
                   jsonl([dict(claude_user("subagentonly prompt", "2026-11-03T10:10:00.000Z"), sessionId="agent-a1")]))
        self.codex = self.write(os.path.join(
            self.home, ".codex/sessions/2026/12/01/rollout-2026-12-01T09-00-00-" + CODEX_ID + ".jsonl"), jsonl(CODEX))
        self.db = os.path.join(self.home, ".cache/agent-history/index.sqlite")

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def run(self, *args):
        env = dict(os.environ, HOME=self.home)
        p = subprocess.run([sys.executable, HISTORY] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=env, cwd=self.home)
        return p.returncode, p.stdout, p.stderr

    def write_codex(self, name, records):
        return self.write(os.path.join(self.home, ".codex/sessions/2026/12/02/rollout-%s.jsonl" % name), jsonl(records))

    def ok(self, test, *args):
        code, out, err = self.run(*args)
        test.assertEqual(code, 0, out + err)
        return out

    def cleanup(self):
        shutil.rmtree(self.home, ignore_errors=True)


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.h = History()

    def tearDown(self):
        self.h.cleanup()

    def test_index_writes_sqlite_and_leaves_transcripts_untouched(self):
        def snapshot():
            out = {}
            for root, _, files in os.walk(self.h.home):
                for f in files:
                    p = os.path.join(root, f)
                    if "/.cache/" not in p:
                        with open(p, "rb") as fh:
                            out[p] = (hashlib.sha256(fh.read()).hexdigest(), os.stat(p).st_mtime)
            return out
        before = snapshot()
        self.h.ok(self, "index")
        self.assertTrue(os.path.isfile(os.path.join(self.h.home, ".cache/agent-history/index.sqlite")))
        self.assertEqual(snapshot(), before)

    def test_search_prints_date_tool_cwd_snippet_and_resume(self):
        out = self.h.ok(self, "search", "frobnicator")
        for want in ("2026-11-03", "claude", "/work/alpha", "frobnicator", "claude --resume " + CLAUDE_ID):
            self.assertIn(want, out)
        self.assertNotIn(CODEX_ID, out)
        out = self.h.ok(self, "search", "zebra")
        for want in ("2026-12-01", "codex", "/work/beta", "zebra", "codex resume " + CODEX_ID):
            self.assertIn(want, out)
        self.assertNotIn(CLAUDE_ID, out)

    def test_search_skips_tool_results_and_subagents(self):
        self.assertNotIn(CLAUDE_ID, self.h.ok(self, "search", "secrettoolresult"))
        self.assertNotIn("agent-a1", self.h.ok(self, "search", "subagentonly"))

    def test_skips_claude_records_the_user_did_not_type(self):
        for word in ("skillbodyonly", "notifonly", "compactonly"):
            self.assertEqual(self.h.ok(self, "search", word), "", word)
        self.assertNotIn("https://skill.example/doc", self.h.ok(self, "show", CLAUDE_ID))

    def test_codex_prompts_and_refs_from_response_items(self):
        self.h.write_codex("items", CODEX_ITEMS)
        self.assertIn("codex resume cx-items", self.h.ok(self, "search", "pelican"))
        for word in ("agentsmdonly", "envonly", "stringoutputonly"):
            self.assertEqual(self.h.ok(self, "search", word), "", word)
        out = self.h.ok(self, "show", "cx-items")
        for ref in ("pull/51", "pull/52", "#53"):
            self.assertIn(ref, out)
        self.assertEqual(self.h.ok(self, "show", CODEX_ID).count("zebra"), 1)

    def test_skips_codex_subagent_threads(self):
        for sid, extra in (("child-1", {"parent_thread_id": CODEX_ID}), ("child-2", {"session_id": CODEX_ID})):
            self.h.write_codex(sid, [
                {"type": "session_meta", "payload": dict({"id": sid, "cwd": "/work/beta"}, **extra)},
                {"type": "event_msg", "timestamp": "2026-12-02T09:00:00.000Z",
                 "payload": {"type": "user_message", "message": "childonly"}}])
        self.assertEqual(self.h.ok(self, "search", "childonly"), "")

    def test_cache_is_private(self):
        paths = ((os.path.dirname(self.h.db), 0o700), (self.h.db, 0o600))
        old = os.umask(0o022)
        try:
            for state in ("new", "loosened"):
                self.h.ok(self, "index")
                for path, mode in paths:
                    self.assertEqual(os.stat(path).st_mode & 0o777, mode, (state, path))
                    os.chmod(path, 0o755)
        finally:
            os.umask(old)

    def test_drops_deleted_transcripts(self):
        self.h.ok(self, "index")
        os.remove(self.h.claude)
        os.remove(os.path.join(self.h.claude[:-len(".jsonl")], "workflows/wf_bbb222.json"))
        self.assertEqual(self.h.ok(self, "search", "frobnicator"), "")
        self.assertEqual(self.h.run("show", CLAUDE_ID)[0], 1)
        self.assertNotIn("wf_bbb222", self.h.ok(self, "runs"))
        self.assertIn(CODEX_ID, self.h.ok(self, "search", "zebra"))

    def test_interrupted_index_keeps_finished_files(self):
        os.makedirs(os.path.join(self.h.home, ".codex/sessions/unreadable.jsonl"))
        self.assertNotEqual(self.h.run("index")[0], 0)
        db = sqlite3.connect(self.h.db)
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT count(*) FROM files WHERE path = ?", (self.h.claude,)).fetchone()[0], 1)

    def test_commands_run_while_another_process_writes(self):
        self.h.ok(self, "index")
        db = sqlite3.connect(self.h.db, isolation_level=None, check_same_thread=False)
        self.addCleanup(db.close)
        db.execute("BEGIN EXCLUSIVE")
        release = threading.Timer(7, db.execute, ("ROLLBACK",))
        release.start()
        self.addCleanup(release.join)
        self.assertIn(CLAUDE_ID, self.h.ok(self, "search", "frobnicator"))
        self.assertTrue(db.in_transaction, "search waited for the writer")
        self.h.write_codex("items", CODEX_ITEMS)
        self.assertIn("cx-items", self.h.ok(self, "search", "pelican"))

    def test_search_filters(self):
        cases = [
            ([], [CLAUDE_ID, CODEX_ID], []),
            (["--tool", "codex"], [CODEX_ID], [CLAUDE_ID]),
            (["--tool", "claude"], [CLAUDE_ID], [CODEX_ID]),
            (["--repo", "alpha"], [CLAUDE_ID], [CODEX_ID]),
            (["--since", "2026-11-15"], [CODEX_ID], [CLAUDE_ID]),
            (["--since", "2026-11-03"], [CLAUDE_ID, CODEX_ID], []),
        ]
        for flags, present, absent in cases:
            out = self.h.ok(self, "search", "quokka", *flags)
            for sid in present:
                self.assertIn(sid, out, flags)
            for sid in absent:
                self.assertNotIn(sid, out, flags)
        out = self.h.ok(self, "search", "quokka", "--limit", "1")
        self.assertEqual(out.count("resume"), 1, out)

    def test_show_prints_prompts_in_order_and_refs(self):
        out = self.h.ok(self, "show", CLAUDE_ID)
        first, second = out.find("frobnicator widget"), out.find("add tests for the gizmo")
        self.assertTrue(0 <= first < second, out)
        self.assertNotIn("secrettoolresult", out)
        for ref in ("CR-123456", "https://github.com/acme/widgets/pull/42", "#77"):
            self.assertIn(ref, out)
        self.assertIn("refactor the zebra parser", self.h.ok(self, "show", CODEX_ID))

    def test_runs_lists_each_workflow_run_once(self):
        out = self.h.ok(self, "runs")
        lines = out.splitlines()
        ship = [l for l in lines if "wf_aaa111" in l]
        review = [l for l in lines if "wf_bbb222" in l]
        self.assertEqual(len(ship), 1, out)
        self.assertEqual(len(review), 1, out)
        for line, name in ((ship[0], "ship"), (review[0], "review")):
            for want in (name, "2026-11-03", CLAUDE_ID):
                self.assertIn(want, line)
        self.assertNotIn("wf_", self.h.ok(self, "runs", "--repo", "beta"))
        self.assertIn("wf_aaa111", self.h.ok(self, "runs", "--repo", "alpha"))

    def test_reindexes_when_transcripts_are_newer(self):
        self.h.ok(self, "index")
        with open(self.h.claude, "a") as f:
            f.write(jsonl([claude_user("third prompt about the wombat", "2026-11-03T12:00:00.000Z")]))
        later = time.time() + 5
        os.utime(self.h.claude, (later, later))
        self.assertIn(CLAUDE_ID, self.h.ok(self, "search", "wombat"))
        out = self.h.ok(self, "show", CLAUDE_ID)
        self.assertIn("wombat", out)
        for once in ("frobnicator widget", "pull/42"):
            self.assertEqual(out.count(once), 1, out)
        newer = self.h.write(os.path.join(self.h.home, ".claude/projects/-work-gamma/sess-claude-2.jsonl"),
                             jsonl([dict(claude_user("ocelot run", "2026-11-04T10:00:00.000Z"),
                                         sessionId="sess-claude-2", cwd="/work/gamma")]))
        os.utime(newer, (later + 5, later + 5))
        self.assertIn("sess-claude-2", self.h.ok(self, "search", "ocelot"))

    def test_index_skips_files_with_unchanged_mtime_and_size(self):
        self.h.ok(self, "index")
        st = os.stat(self.h.claude)
        with open(self.h.claude) as f:
            text = f.read()
        self.h.write(self.h.claude, text.replace("frobnicator", "xxxxxxxxxxx"))
        os.utime(self.h.claude, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.h.ok(self, "index")
        self.assertIn(CLAUDE_ID, self.h.ok(self, "search", "frobnicator"))

    def test_installed_like_agent_gate(self):
        with open(os.path.join(BIN, "install-home.sh")) as f:
            install = f.read()
        self.assertTrue('install_file "$REPO_DIR/bin/agent-history" "$HOME/bin/agent-history"' in install,
                        "install-home.sh does not install bin/agent-history")
        self.assertTrue(re.search(r'chmod \+x [^\n]*"\$HOME/bin/agent-history"', install),
                        "install-home.sh does not chmod +x agent-history")
        with open(os.path.join(REPO, ".gitignore")) as f:
            self.assertTrue("!bin/agent-history\n" in f.read(), ".gitignore does not allowlist bin/agent-history")


if __name__ == "__main__":
    unittest.main()
