"""Tests for the saved workflows' control flow, run under node with stubbed agents."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Each agent call is answered by the longest reply key that starts its label; {"throw": msg} rejects.
HARNESS = """
const fs = require('fs')
const { file, args, replies, reviews } = JSON.parse(fs.readFileSync(0, 'utf8'))
const calls = [], logs = [], events = [], reviewed = []
const tick = () => new Promise(r => setTimeout(r, 1))
const agent = async (prompt, opts) => {
  events.push('start ' + opts.label)
  await tick()
  events.push('end ' + opts.label)
  calls.push({ label: opts.label, prompt, agentType: opts.agentType, schema: opts.schema })
  const key = Object.keys(replies).filter(k => opts.label.startsWith(k)).sort((x, y) => y.length - x.length)[0]
  const r = key === undefined ? 'ok' : replies[key]
  if (r && r.throw) throw new Error(r.throw)
  return r
}
const parallel = fs => Promise.all(fs.map(f => f().catch(() => null)))
const pipeline = (items, ...stages) => Promise.all(items.map(async item => {
  let v = item
  for (const s of stages) v = await s(v, item)
  return v
}))
const workflow = async (name, args) => {
  reviewed.push(args)
  events.push('start review')
  await tick()
  events.push('end review')
  const r = reviews.shift()
  if (r && r.throw) throw new Error(r.throw)
  return r
}
const src = fs.readFileSync(file, 'utf8').replace('export const meta', 'const meta')
const AsyncFunction = (async () => {}).constructor
new AsyncFunction('args', 'agent', 'parallel', 'pipeline', 'workflow', 'phase', 'log', src)(
  args, agent, parallel, pipeline, workflow, () => {}, m => logs.push(m))
  .then(result => console.log(JSON.stringify({ result, calls, logs, events, reviewed })))
"""

TASK = {"repo": "/r", "tree": "/t", "slug": "s", "base": "b", "spec": "/spec", "change_class": "bugfix", "task": "x",
        "ledger": "/l"}
IMPL = {"worktree": "/t", "summary": "did it", "tests": ["TestX"]}
GATE = {"pass": True, "block": "GATE  PASS"}
DONE = {"done": True, "pass": True, "tier": "full", "reason": "", "text": "DONE BLOCK"}
R1 = {"review_id": "i", "ledger": "/l", "verified": [], "text": "REVIEW round 1", "stop_condition": "s", "failed_lanes": []}
R2 = {"text": "REVIEW round 2", "new_blockers": [], "fix_blockers": [], "verified": [], "stop_condition": "s",
      "failed_lanes": []}
BUILD = {"setup": TASK, "red": IMPL, "green": IMPL, "gate": GATE, "done": DONE}
RESUME = {"resume": dict(TASK, apply=[{"key": "B1", "claim": "c"}]), "gate": GATE, "done": DONE}
PREP = {"repo": "/r", "tree": "/t", "base": "b", "head": "h", "review_id": "id", "pack": "/p", "ledger": "/l",
        "change_class": "security", "go_changed": False, "stop_condition": "no verified blocker", "ledger_keys": []}


def finding(claim, line=1, file="a.go"):
    return {"lens": "correctness", "severity": "blocker", "file": file, "line": line, "claim": claim, "repro": "r"}


@unittest.skipUnless(shutil.which("node"), "node not installed")
class WorkflowTest(unittest.TestCase):
    def play(self, name, args, replies, reviews=()):
        p = subprocess.run(["node", "-e", HARNESS], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, input=json.dumps({
                               "file": os.path.join(ROOT, ".claude", "workflows", name + ".js"), "args": args,
                               "replies": replies, "reviews": list(reviews)}))
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        out["labels"] = [c["label"] for c in out["calls"]]
        out["prompts"] = {c["label"]: c["prompt"] for c in out["calls"]}
        return out

    def test_blocked_setup_stops_before_red(self):
        for name in ("ship", "fix"):
            out = self.play(name, "x", {"setup": dict(TASK, blocked="SPEC changed since approval")})
            self.assertEqual(out["labels"], ["setup"])
            self.assertIn("BLOCKED  SPEC changed", out["result"]["text"])

    def test_fix_stops_when_not_reproduced(self):
        replies = dict(BUILD, red=dict(IMPL, tests=[], summary="need logs"))
        out = self.play("fix", "x", replies)
        self.assertEqual(out["labels"], ["setup", "red"])
        self.assertIn("NOT REPRODUCED  need logs", out["result"]["text"])
        self.assertIn("green", self.play("ship", "x", replies, [R1])["labels"])

    def test_spec_ships_only_without_open_blockers(self):
        for name in ("ship", "fix"):
            for new, by_fix, ships in ((["B2"], [], False), ([], [], True), (["B2"], ["B2"], True),
                                       (["B2", "B3"], ["B2"], False)):
                out = self.play(name, "--apply B1", RESUME, [dict(R2, new_blockers=new, fix_blockers=by_fix)])
                done = out["prompts"]["done"]
                self.assertEqual("/spec/.shipped" in done, ships, (new, by_fix))
                self.assertEqual("HANDOFF" in done, not ships, (new, by_fix))

    def test_failed_gate_after_the_targeted_fix_stops(self):
        replies = dict(RESUME, **{"gate after targeted fix": {"pass": False, "block": "GATE  FAIL", "errors": ["e"]}})
        for name in ("ship", "fix"):
            out = self.play(name, "--apply B1", replies, [dict(R2, new_blockers=["B2"], fix_blockers=["B2"])])
            self.assertEqual(out["labels"][-1], "gate after targeted fix (retry)")
            self.assertRegex(out["result"]["text"], r"(?s)^GATE  FAIL.*\nNEXT  .*/t\b")

    def test_done_needs_the_final_check(self):
        for name in ("ship", "fix"):
            self.assertEqual(self.play(name, "x", BUILD, [R1])["result"]["text"], "DONE BLOCK")
            for reply in (dict(DONE, done=False, reason="files changed"), dict(DONE, tier="handoff"),
                          dict(DONE, **{"pass": False}), None):
                for args, replies, reviews in (("x", BUILD, [R1]), ("--apply B1", RESUME, [R2])):
                    with self.subTest(name=name, reply=reply, args=args):
                        text = self.play(name, args, dict(replies, done=reply), reviews)["result"]["text"]
                        self.assertTrue(text.startswith("NOT DONE  "), text)
                        self.assertNotIn("DONE BLOCK", text)
                        self.assertIn(reply["reason"] if reply else "", text)

    def test_first_gate_overlaps_review(self):
        fail = {"pass": False, "block": "GATE  FAIL", "errors": ["e"]}
        for name in ("ship", "fix"):
            events = self.play(name, "x", BUILD, [R1])["events"]
            self.assertLess(events.index("start review"), events.index("end gate"))
            self.assertLess(events.index("start gate"), events.index("end review"))
            # A gate fix changes the code after round 1, so round 2 has to see it.
            out = self.play(name, "x", dict(BUILD, gate=fail, **{"gate (retry)": GATE}), [R1, R2])
            self.assertEqual(out["events"].count("start review"), 2)
            self.assertLess(out["events"].index("end review"), out["events"].index("start gate fix"))
            self.assertIn("REVIEW round 2", out["prompts"]["done"])
            tree = {"worktree": "/t", "base": "b", "change_class": "bugfix"}
            self.assertEqual(out["reviewed"], [dict(tree, mode="round1"),
                                               dict(tree, mode="round2", review_id="i", fixed=[])])
            out = self.play(name, "x", dict(BUILD, gate=fail), [R1])
            self.assertTrue(out["result"]["text"].startswith("GATE  FAIL"), out["result"]["text"])

    def test_review_is_saved_for_a_later_apply(self):
        first, second = {"name": "codex", "error": "boom1"}, {"name": "verify", "error": "boom2"}
        fail = {"pass": False, "block": "GATE  FAIL", "errors": ["e"]}
        r1 = dict(R1, failed_lanes=[first])

        def saved(out):
            return [json.loads(c["prompt"].split("\n")[1]) for c in out["calls"] if c["label"] == "record review"]
        for name in ("ship", "fix"):
            for reply in (IMPL, {"throw": "implementer stopped"}):
                out = self.play(name, "x", dict(BUILD, gate=fail, **{"gate fix": reply}), [r1])
                self.assertEqual(saved(out), [{"review_id": "i", "ledger": "/l", "failed_lanes": [first],
                                               "summary": "did it"}])
                self.assertIn(reply.get("throw", "GATE  FAIL"), out["result"]["text"])
            resumed = dict(RESUME, resume=dict(RESUME["resume"], failed_lanes=[first]))
            for r2 in (R2, dict(R2, new_blockers=["B2"], fix_blockers=["B2"])):
                out = self.play(name, "--apply B1", dict(resumed, **{"targeted fix": dict(IMPL, blocked="b")}),
                                [dict(r2, failed_lanes=[second])])
                self.assertEqual(saved(out), [{"failed_lanes": [first, second]}])
            for field in ("failed_lanes", "summary", "review_id", "ledger", "also"):
                self.assertIn(field, out["prompts"]["resume"])

    def test_fixes_reach_the_implementer_and_blocked_ones_stop(self):
        also = {"line": 90, "claim": "c2", "repro": "REPRO2", "fix": "FIX2"}
        found = {"key": "B1", "claim": "c", "severity": "blocker", "also": [also]}
        targeted = dict(R2, new_blockers=["B2"], fix_blockers=["B2"])
        for name in ("ship", "fix"):
            out = self.play(name, "x --auto", BUILD, [dict(R1, verified=[found]), R2])
            self.assertIn("FIX2", out["prompts"]["fix pass"])
            self.assertEqual(out["reviewed"][1]["fixed"], ["B1"])
            self.assertIn("did it", out["prompts"]["done"])
            finding_fields = out["calls"][0]["schema"]["properties"]["apply"]["items"]["properties"]
            self.assertLessEqual({"file", "line", "repro", "also", "fix"}, set(finding_fields))
            for label, reviews, key in (("fix pass", [], "B1"), ("targeted fix", [targeted], "B2")):
                for reply in (dict(IMPL, blocked="test contradicts spec"), None):
                    with self.subTest(name=name, label=label, reply=reply):
                        out = self.play(name, "--apply B1", dict(RESUME, **{label: reply}), reviews)
                        self.assertEqual(out["labels"][-1], label)
                        self.assertRegex(out["result"]["text"], r"(?s)^BLOCKED  .*still open: %s" % key)

    def test_ship_and_fix_report_failed_lanes(self):
        first, second = {"name": "codex", "error": "boom1"}, {"name": "lens:tests", "error": "boom2"}
        r1 = dict(R1, failed_lanes=[first])
        finding = dict(r1, verified=[{"key": "B1", "claim": "c", "severity": "blocker"}])
        resumed = dict(RESUME, resume=dict(RESUME["resume"], failed_lanes=[first]))
        for name in ("ship", "fix"):
            for args, replies, reviews, lanes in (
                    ("x", BUILD, [r1], [first]),
                    ("x --auto", BUILD, [finding, dict(R2, failed_lanes=[second])], [first, second]),
                    ("--apply B1", resumed, [R2], [first]),
                    ("--apply B1", RESUME, [{"throw": "boom2"}], [dict(second, name="review round 2")])):
                with self.subTest(name=name, args=args):
                    out = self.play(name, args, replies, reviews)
                    for lane in lanes:
                        self.assertIn("FAILED  %(name)s: %(error)s" % lane, out["result"]["text"])
                    self.assertNotIn(".shipped", out["prompts"]["done"])

    def review(self, args, prep, lanes):
        verdict = {"verdicts": [{"id": "f%d" % i, "verified": True, "severity": "blocker", "note": ""}
                                for i in range(1, 9)]}
        return self.play("review", args, dict({"prepare": dict(PREP, **prep), "verify": verdict,
                                               "codex": {"findings": []}, "lens": {"findings": []}}, **lanes))

    def test_round_two_keys_continue_from_the_ledger(self):
        lanes = {"codex": {"findings": [finding("new")]}}
        out = self.review({"mode": "round2", "review_id": "id", "fixed": ["B1"]}, {"ledger_keys": ["B1", "B2", "S4"]}, lanes)
        self.assertEqual([f["key"] for f in out["result"]["verified"]], ["B3"])
        self.assertEqual(self.review("", {}, lanes)["result"]["verified"][0]["key"], "B1")

    def test_continue_uses_the_latest_ledger(self):
        out = self.review("--continue", {"review_id": ""}, {})
        self.assertEqual(out["labels"], ["prepare"])
        self.assertIn("no earlier review", out["result"]["text"])
        self.assertIn("most recently modified <tree>/.agent/review/*/ledger.json", out["prompts"]["prepare"])
        self.assertNotIn("date +%F", out["prompts"]["prepare"])

    def test_failed_lens_keeps_codex_source(self):
        out = self.review("", {}, {"lens:tests": None, "codex": {"findings": [finding("c")]}, "lens": {"findings": []}})
        self.assertIn('"source": "codex"', out["prompts"]["record"])

    def test_local_lanes_run_when_they_match_the_remote(self):
        prep = {"remote_url": "git@github.com:acme/widgets.git", "tree": "/tree", "base": "base-sha", "head": "head-sha",
                "pack": "/pack.md"}
        always = {"name": "extra", "agentType": "extra-reviewer", "when": "always"}
        for lanes, want in ((None, []), ([], []), ([always], ["lane:extra"]),
                            ([dict(always, when="acme/")], ["lane:extra"]), ([dict(always, when="other/")], []),
                            ([always, dict(always, name="second", when="widgets")], ["lane:extra", "lane:second"])):
            with self.subTest(lanes=lanes):
                out = self.review("", dict(prep, **({} if lanes is None else {"local_lanes": lanes})),
                                  {"lane:": {"findings": []}})
                self.assertEqual([n for n in out["labels"] if n.startswith("lane:")], want)
                calls = {c["label"]: c for c in out["calls"]}
                self.assertIn("~/.claude/review-lanes.json", calls["prepare"]["prompt"])
                for field in ("local_lanes", "remote_url"):
                    self.assertIn(field, calls["prepare"]["schema"]["properties"])
                for name in want:
                    self.assertEqual(calls[name]["agentType"], "extra-reviewer")
                    self.assertEqual(calls[name]["schema"], calls["codex lane"]["schema"])
                    for text in ("/pack.md", "/tree", "base-sha", "head-sha", "correctness, security, tests"):
                        self.assertIn(text, calls[name]["prompt"])

    def test_local_lane_findings_carry_the_lane_name_and_failures_are_logged(self):
        lanes = [{"name": n, "agentType": n, "when": "always"} for n in ("throws", "empty", "works")]
        out = self.review("", {"local_lanes": lanes, "remote_url": ""}, {
            "lane:throws": {"throw": "no such agent"}, "lane:empty": None, "lane:works": {"findings": [finding("w")]},
            "codex": {"findings": [finding("c", 50)]}})
        record = out["prompts"]["record"]
        self.assertEqual(len(out["result"]["verified"]), 2)
        for source in ("works", "codex"):
            self.assertIn('"source": "%s"' % source, record)
        for name, failed in (("throws", True), ("empty", True), ("works", False)):
            self.assertEqual(any(name in m for m in out["logs"]), failed, (name, out["logs"]))

    def test_failed_lanes_are_reported(self):
        prep = {"remote_url": "", "local_lanes": [{"name": "extra", "agentType": "extra", "when": "always"}]}
        clean = {"codex": {"findings": [], "error": ""}, "lane:extra": {"findings": []}}
        thrown, returned, nothing = {"throw": "lane exploded"}, {"findings": [], "error": "lane exploded"}, None
        for args in ("", {"mode": "round1"}):
            for failed in ({}, {"codex": thrown}, {"codex": returned}, {"codex": nothing}, {"lens:tests": thrown},
                           {"lens:tests": returned}, {"lens:tests": nothing}, {"lane:extra": thrown},
                           {"lane:extra": returned}, {"lane:extra": nothing},
                           {"codex": returned, "lens:tests": nothing, "lane:extra": thrown}):
                with self.subTest(args=args, failed=failed):
                    works = {"lens:correctness": {"findings": [finding("w")]}}
                    result = self.review(args, prep, dict(clean, record="REVIEW", **works, **failed))["result"]
                    self.assertEqual([f["claim"] for f in result["verified"]], ["w"])
                    self.assertTrue(result["text"].startswith("REVIEW"), result["text"])
                    self.assertEqual(len(result["failed_lanes"]), len(failed), result["failed_lanes"])
                    for label, reply in failed.items():
                        lane, = [f for f in result["failed_lanes"] if label.split(":")[-1] in f["name"]]
                        self.assertIn("lane exploded" if reply else "", lane["error"])
                        self.assertTrue(lane["error"])
                        self.assertRegex(result["text"], r"%s\b.*%s" % (re.escape(lane["name"]), re.escape(lane["error"])))
                    if not failed:
                        self.assertNotRegex(result["text"], r"(?i)fail|codex|extra")
        schemas = {c["label"]: c.get("schema") for c in self.review("", {}, {})["calls"]}
        self.assertIn("error", schemas["codex lane"]["properties"])
        with open(os.path.join(ROOT, ".claude", "agents", "codex.md")) as f:
            self.assertRegex(" ".join(f.read().split()), r"`error`")

    def test_api_compat_lens_needs_a_crd_change_in_a_feature_or_refactor(self):
        for change_class, crd_changed, args, want in (
                ("feature", True, "", True), ("refactor", True, "", True), ("feature", False, "", False),
                ("bugfix", True, "", False), ("feature", True, {"mode": "round2", "review_id": "id"}, False)):
            with self.subTest(change_class=change_class, crd_changed=crd_changed, args=args):
                out = self.review(args, {"change_class": change_class, "crd_changed": crd_changed}, {})
                self.assertEqual("lens:api-compat" in out["labels"], want)
                self.assertEqual("api-compat" in out["prompts"]["codex lane"], want)
                self.assertIn("crd_changed", out["calls"][0]["schema"]["required"])
                for label in out["labels"]:
                    if label.startswith("lens:"):
                        self.assertTrue(os.path.exists(os.path.join(ROOT, ".agents", "skills", "review", "references",
                                                                    "lenses", label[5:] + ".md")), label)

    def test_duplicates_merge_by_line_or_claim(self):
        claim = "reconcile ignores the error returned by patchStatus"
        for first, second, count in (
                (finding(claim, 10), finding("the error patchStatus returned is ignored in reconcile", 90), 1),
                (finding(claim, 10), finding("unrelated wording", 13), 1),
                (finding(claim, 10), finding(claim, 90, "b.go"), 2),
                (finding(claim, 10), finding("reconcile leaks a goroutine after the context is canceled", 90), 2),
                (finding("the lock is not held when it is read", 10),
                 finding("the file is not closed when it is empty", 90), 2)):
            with self.subTest(second=second):
                out = self.review("", {}, {"codex": {"findings": [first, second]}})
                self.assertEqual(len(out["result"]["verified"]), count)

    def test_verdicts_are_per_location(self):
        create = dict(finding("createPod ignores the error returned by Patch", 10), repro="CREATE_REPRO", fix="FIX_CREATE")
        delete = dict(finding("deletePod ignores the error returned by Patch", 90), repro="DELETE_REPRO", fix="FIX_DELETE")
        fields = ("line", "claim", "repro", "fix")
        both, only_delete = {"f1": "blocker", "f2": "blocker"}, {"f2": "blocker"}
        for name, verdicts, want in (
                ("both reproduce", both, [create, delete]), ("only the second", only_delete, [delete]),
                ("the second is worse", {"f1": "nit", "f2": "blocker"}, [delete, create]), ("neither", {}, [])):
            with self.subTest(name):
                reply = {"verdicts": [{"id": i, "verified": i in verdicts, "severity": verdicts.get(i, "nit"), "note": "n"}
                                      for i in ("f1", "f2")]}
                out = self.review("", {}, {"codex": {"findings": [create, delete]}, "verify": reply})
                got = [{k: x[k] for k in fields} for f in out["result"]["verified"] for x in [f] + f["also"]]
                self.assertEqual(got, [{k: x[k] for k in fields} for x in want])
                self.assertLessEqual(len(out["result"]["verified"]), 1)
                record = json.JSONDecoder().raw_decode(out["prompts"]["record"].split("Round data:\n")[1])[0]
                self.assertEqual([d["id"] for d in record["dropped"]], [i for i in ("f1", "f2") if i not in verdicts])

    def test_other_verdicts(self):
        a, b, c = finding("a", 10), finding("b", 11), finding("c", 90)

        def verdict(i, **fields):
            return dict({"id": i, "verified": True, "severity": "blocker", "note": "n"}, **fields)
        for name, verdicts, want, by_fix, failed in (
                ("an old blocker next to one the fix caused", [verdict("f1"), verdict("f2", caused_by_fix=True)],
                 {"a", "b"}, ["b"], 1),
                ("a finding that would undo a fix", [verdict("f1", reverses_ledger=True), verdict("f2"), verdict("f3")],
                 {"b", "c"}, [], 0),
                ("no verdicts", None, set(), [], 1)):
            with self.subTest(name):
                out = self.review({"mode": "round2", "review_id": "id"}, {}, {
                    "codex": {"findings": [a, b, c]}, "verify": verdicts and {"verdicts": verdicts}})
                result = out["result"]
                claims = {f["key"]: f["claim"] for f in result["verified"]}
                self.assertEqual(set(claims.values()), want)
                self.assertEqual([claims[k] for k in result["fix_blockers"]], by_fix)
                self.assertEqual([f["name"] for f in result["failed_lanes"]], ["verify"] * failed)
                self.assertEqual("FAILED  verify" in result["text"], bool(failed))

    def test_spec_reports_failed_codex_lanes(self):
        ctx = {"repo": "/r", "spec_dir": "/specs", "slug": "s", "date": "d", "pack": "/p", "task": "x"}
        spec = {"proposal": {}, "requirements": [], "tasks": [], "notes": []}
        clean = {"context": ctx, "draft": spec, "judge": spec, "attack": {"findings": []}, "write": "SPEC  /specs/d-s"}
        thrown, nothing = {"throw": "lane exploded"}, None
        bad_draft, bad_attack = dict(spec, error="lane exploded"), {"findings": [], "error": "lane exploded"}
        for failed in ({}, {"draft: codex": thrown}, {"draft: codex": bad_draft}, {"draft: codex": nothing},
                       {"attack: codex": thrown}, {"attack: codex": bad_attack}, {"attack: codex": nothing},
                       {"draft: codex": bad_draft, "attack: codex": thrown},
                       {"draft: claude": nothing, "draft: codex": bad_draft}):
            with self.subTest(failed=failed):
                out = self.play("spec", "x", dict(clean, **failed))
                result = out["result"]
                self.assertTrue(result["text"].startswith("SPEC"), result["text"])
                self.assertEqual("write" in out["labels"], "draft: claude" not in failed)
                for label, reply in failed.items():
                    if label == "draft: claude":
                        continue
                    lane, = [f for f in result["failed_lanes"] if f["name"] == label]
                    self.assertTrue(lane["error"])
                    self.assertIn("lane exploded" if reply else "", lane["error"])
                    self.assertIn("FAILED  %(name)s: %(error)s" % lane, result["text"])
                if not failed:
                    self.assertEqual(result["failed_lanes"], [])
                    self.assertNotIn("FAILED", result["text"])
        calls = {c["label"]: c for c in self.play("spec", "x", clean)["calls"]}
        for label in ("draft: codex", "attack: codex"):
            self.assertEqual(calls[label].get("agentType"), "codex")
            self.assertIn("error", calls[label]["schema"]["properties"])

    def test_research_reports_dropped_gaps_and_lanes(self):
        claims = {"claims": [{"claim": "c"}], "gaps": []}
        out = self.play("research", "q", {
            "scope": {"question": "q", "out_dir": "/o", "date": "d", "subquestions": [], "lanes": ["docs", "internal"],
                      "prior": []},
            "internal": {"throw": "no such agent"}, "docs": claims,
            "verify": {"path": "/c", "counts": {"verified": 1, "dropped": 0, "stale": 0}},
            "critique": {"missing": list("1234567"), "wrong": [], "stale": [], "verdict": "holds"}})
        self.assertIn("critic named 7 gaps; gap-fill covered the first 5", out["logs"])
        self.assertIn("unavailable: internal", out["prompts"]["summary"])
        prompts = [c["prompt"] for c in out["calls"] if c["label"] == "verify:docs"]
        for prompt, name in zip(prompts, ("docs", "docs.gap")):
            self.assertIn("verify-claims /o/claims.%s.raw.json --expect 1 " % name, prompt)
        self.assertEqual(len(prompts), 2)



@unittest.skipUnless(shutil.which("node"), "node not installed")
class SharedInstructionsTest(unittest.TestCase):
    play = WorkflowTest.play

    def test_workflows_and_skills_point_to_the_same_files(self):
        skills = os.path.join(ROOT, ".agents", "skills")
        for name in ("spec", "ship", "fix", "review", "research"):
            with self.subTest(name):
                with open(os.path.join(ROOT, ".claude", "workflows", name + ".js")) as f:
                    js = f.read()
                refs = re.search(r"const REFS = '~/\.agents/skills/(.*)'", js)
                js = js.replace("${REFS}", refs.group(1) if refs else "")
                workflow = set(re.findall(r"[\w-]+/references/[\w-]+\.md", js))
                with open(os.path.join(skills, name, "SKILL.md")) as f:
                    skill = {(other or name) + "/" + path for other, path in
                             re.findall(r"`(?:\.\./([\w-]+)/)?(references/[\w-]+\.md)`", f.read())}
                self.assertEqual(workflow, skill)
                self.assertTrue(workflow)
                for path in workflow:
                    self.assertTrue(os.path.exists(os.path.join(skills, path)), path)
        for name in ("ship", "fix"):
            prompts = self.play(name, "x", BUILD, [R1])["prompts"]
            for stage in ("red", "green", "gate", "done"):
                self.assertIn("/ship/references/%s.md" % stage, prompts[stage], name)
        with open(os.path.join(ROOT, ".claude", "workflows", "review.js")) as f:
            table = re.search(r"const LENSES = \{\n(.*?)\n\}", f.read(), re.S).group(1)
        lenses = {k: re.findall(r"'([\w-]+)'", v) for k, v in re.findall(r"^  (\w+): \[(.*)\]", table, re.M)}
        with open(os.path.join(skills, "review", "SKILL.md")) as f:
            rows = re.findall(r"^   \| (\w+) \| ([\w, -]+) \|$", f.read(), re.M)
        self.assertEqual(lenses, {k: v.split(", ") for k, v in rows if k != "Change"})
        for lens in {x for v in lenses.values() for x in v} | {"go", "api-compat"}:
            self.assertTrue(os.path.exists(os.path.join(skills, "review", "references", "lenses", lens + ".md")), lens)


class CodexRunnerTest(unittest.TestCase):
    STUBS = {
        "uname": 'echo "$FAKE_OS"\n',
        "rex": 'echo rex >> "$LOG"\nwhile [ "$1" != -- ]; do shift; done\nshift\nexec "$@"\n',
        "codex": 'echo "codex $*" >> "$LOG"\nwhile [ "$1" != -o ]; do shift; done\ncat > "$2"\n',
    }

    def test_command_runs_codex_directly_except_in_rex_on_macos(self):
        with open(os.path.join(ROOT, ".claude", "agents", "codex.md")) as f:
            command = re.search(r"^```\n(.*?)^```$", f.read(), re.S | re.M).group(1)
        for name, value in (("prompt, verbatim", '{"findings": []}'), ("profile", "review"), ("dir", "/tree"),
                            ("schema", "findings"), ("lane", "l")):
            command = command.replace("<%s>" % name, value)
        for system, server, via_rex in (("Linux", "", False), ("Linux", "s", False), ("Darwin", "", False),
                                        ("Darwin", "s", True)):
            with self.subTest(system=system, server=server), tempfile.TemporaryDirectory() as tmp:
                for name, body in self.STUBS.items():
                    path = os.path.join(tmp, name)
                    with open(path, "w") as f:
                        f.write("#!/bin/sh\n" + body)
                    os.chmod(path, 0o755)
                log = os.path.join(tmp, "log")
                env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], TMPDIR=tmp, HOME=tmp, LOG=log,
                           FAKE_OS=system, REX_SERVER=server)
                p = subprocess.run(["bash", "-c", command], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   universal_newlines=True, env=env)
                self.assertEqual((p.returncode, p.stdout.strip(), p.stderr), (0, '{"findings": []}', ""))
                with open(log) as f:
                    calls = f.read().splitlines()
                self.assertEqual("rex" in calls, via_rex)
                self.assertRegex(calls[-1], r"^codex exec -p review -C /tree --sandbox read-only .*"
                                            r"--output-schema %s/\.codex/schemas/findings\.json -o %s/" % (tmp, tmp))


if __name__ == "__main__":
    unittest.main()
