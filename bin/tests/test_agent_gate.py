"""Tests for agent-gate and agent-guard against throwaway Go repos.

Run: python3 -m unittest discover -s bin/tests -v
"""
import fcntl
import importlib.machinery
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import types
import unittest

from run import slow

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(BIN, "agent-gate")
GUARD = os.path.join(BIN, "agent-guard")
VERIFY = os.path.join(BIN, "verify-claims")
ENV = dict(os.environ, GOTOOLCHAIN="local", GOFLAGS="-mod=mod", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t", HOME=os.environ.get("HOME", "/tmp"),
           AGENT_GATE_NO_SLOT="1")

CALC = """package calc

// Add returns a + b.
func Add(a, b int) int { return a + b }

// IsPositive reports whether n is above zero.
func IsPositive(n int) bool { return n > 0 }
"""
CALC_TEST = """package calc

import "testing"

func TestAdd(t *testing.T) {
	if Add(1, 2) != 3 {
		t.Fatal("bad")
	}
}
"""
MAX = """
// Max returns the larger of a and b.
func Max(a, b int) int {
	if a > b {
		return a
	}
	return b
}
"""

CRD = """apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.example.com
spec:
  group: example.com
  names: {kind: Widget, listKind: WidgetList, plural: widgets, singular: widget}
  scope: Namespaced
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          size: {type: integer}
          color: {type: string}
"""


def go_test(name, cond):
    return "\nfunc %s(t *testing.T) {\n\tif %s {\n\t\tt.Fatal(\"bad\")\n\t}\n}\n" % (name, cond)


def sh(args, cwd, stdin=None, env=None):
    p = subprocess.run(args, cwd=cwd, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, env=env or ENV)
    return p.returncode, p.stdout, p.stderr


def load_script(path):
    loader = importlib.machinery.SourceFileLoader(os.path.basename(path).replace("-", "_"), path)
    mod = types.ModuleType(loader.name)
    mod.__file__ = path
    exec(compile(loader.get_data(path), path, "exec"), mod.__dict__)
    return mod


class Repo(object):
    def __init__(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="agent-gate-"))
        self.write("go.mod", "module example.com/fx\n\ngo 1.22\n")
        self.write("pkg/calc/calc.go", CALC)
        self.write("pkg/calc/calc_test.go", CALC_TEST)
        self.write("README.md", "fixture\n")
        sh(["git", "init", "-q", "-b", "main"], self.dir)
        sh(["git", "add", "-A"], self.dir)
        sh(["git", "commit", "-qm", "base"], self.dir)

    def path(self, rel):
        return os.path.join(self.dir, rel)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), "w") as f:
            f.write(textwrap.dedent(text) if text.startswith("\n") else text)

    def append(self, rel, text):
        with open(self.path(rel), "a") as f:
            f.write(text)

    def gate(self, *args, stdin=None):
        return sh([sys.executable, GATE, "-C", self.dir] + list(args), self.dir, stdin=stdin)

    def guard(self, payload):
        payload.setdefault("cwd", self.dir)
        return sh([sys.executable, GUARD], self.dir, stdin=json.dumps(payload))

    def commit(self, rel, text):
        self.write(rel, text)
        sh(["git", "add", rel], self.dir)
        sh(["git", "commit", "-qm", "add " + rel], self.dir)

    def git(self, *args):
        return sh(["git"] + list(args), self.dir)[1].strip()

    def spec(self, check, rel=".agent/specs/s"):
        """Write, approve and link a one-requirement spec."""
        sd = self.path(rel)
        for n, text in (
                ("proposal.md", "## Why\nx\n## What Changes\nx\n## Non-goals\nx\n## Stop condition\nx\n"),
                ("tasks.md", "## 1. Impl\n- [ ] 1.1 do it\n"),
                ("delta.md", "## ADDED Requirements\n\n### Requirement: REQ-max-1 Max\nMax SHALL return the larger.\n\n"
                             "#### Scenario: a smaller\n- **WHEN** a < b\n- **THEN** b\n"),
                ("acceptance.json", json.dumps([{"id": "REQ-max-1", "kind": "test", "check": check}]))):
            self.write(os.path.join(rel, n), text)
        self.gate("spec", "approve", sd)
        self.gate("task", "init", "--spec", sd)
        return sd

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class GateTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()

    def tearDown(self):
        self.r.cleanup()

    def evidence(self):
        with open(self.r.path(".agent/evidence.json")) as f:
            return json.load(f)

    def check(self, name):
        return next(c for c in self.evidence()["checks"] if c["name"] == name)

    @slow
    def test_clean_change_passes(self):
        self.r.append("pkg/calc/calc.go", "\n// Max returns the larger of a and b.\nfunc Max(a, b int) int {\n"
                      "\tif a > b {\n\t\treturn a\n\t}\n\treturn b\n}\n")
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestMax(t *testing.T) {\n\tif Max(1, 2) != 2 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, err = self.r.gate("full")
        self.assertEqual(code, 0, out + err)
        self.assertIn("GATE  PASS", out)
        self.assertEqual(self.check("test value")["summary"], "1/1 new tests fail on base")
        code, out, _ = self.r.gate("report")
        self.assertEqual(code, 0)
        self.assertIn("go test -race", out)

    @slow
    def test_cached_result_is_reused(self):
        self.r.append("pkg/calc/calc.go", "\nfunc max2(a, b int) int { return a }\n")
        self.r.gate("full")
        size = os.path.getsize(self.r.path(".agent/gate/test.log"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(os.listdir(self.r.path(".agent/gate/cache"))), 1)
        self.assertEqual(os.path.getsize(self.r.path(".agent/gate/test.log")), size, "tests ran again")

    def test_cached_verdict_brings_back_its_own_evidence(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "! grep -qs BUG t.txt ignored.txt"\n')
        self.r.commit(".gitignore", "ignored.txt\n")
        self.r.write("ignored.txt", "ok")
        self.r.git("add", "-f", "ignored.txt")
        for rel in ("t.txt", "ignored.txt"):
            for text, want in (("BUG", 1), ("ok", 0), ("BUG", 1), ("ok", 0)):
                self.r.write(rel, text)
                code, out, _ = self.r.gate("full")
                self.assertEqual(code, want, (rel, out))
                self.assertIn("GATE  %s" % ("FAIL" if want else "PASS"), out)
                self.assertEqual(self.r.gate("report")[0], want)

        # An edit that keeps the size and the time of the staged file and index is still seen.
        self.r.git("config", "core.trustctime", "false")
        staged = os.path.getmtime(self.r.path("t.txt")) // 1 - 100
        for text, want in (("okk", 0), ("BUG", 1)):
            self.r.write("t.txt", text)
            os.utime(self.r.path("t.txt"), (staged, staged))
            if not want:
                self.r.git("add", "t.txt")
                os.utime(self.r.path(".git/index"), (staged, staged))
            code, out, _ = self.r.gate("full")
            self.assertEqual(code, want, out)

    def test_commit_reuses_the_verdict_for_the_same_tree(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo x >> .agent/runs; ! grep -q BUG t.txt"\n')
        self.r.gate("task", "init", "--base", "HEAD")
        for text, want in (("ok\n", 0), ("BUG\n", 1)):
            self.r.write("t.txt", text)
            self.r.write(".agent/runs", "")
            status = self.r.git("status", "--porcelain")
            self.assertEqual(self.r.gate("full")[0], want)
            self.assertEqual(self.r.git("status", "--porcelain"), status, "the gate changed the index")
            tree = self.evidence()["tree"]
            self.r.commit("t.txt", text)
            head = self.r.git("rev-parse", "HEAD")
            code, out, _ = self.r.gate("full")
            self.assertEqual(code, want, out)
            self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\n", "test_cmd ran again")
            self.assertIn("sha " + head[:7], out)
            self.assertEqual(self.evidence()["sha"], head)
            self.assertEqual([tree, self.evidence()["tree"]], [self.r.git("rev-parse", "HEAD^{tree}")] * 2)

    def test_directory_replaced_by_a_symlink_is_gated(self):
        self.r.commit("d/f.txt", "f\n")
        self.r.commit(".agent-gate.toml", 'test_cmd = "! grep -q BUG t.txt"\n')
        self.r.gate("task", "init", "--base", "HEAD")
        os.rename(self.r.path("d"), self.r.path("e"))
        os.symlink("e", self.r.path("d"))
        for text, want in (("ok\n", 0), ("BUG\n", 1)):
            self.r.write("t.txt", text)
            code, out, _ = self.r.gate("full")
            self.assertEqual(code, want, out)
            self.assertEqual(self.check("test_cmd")["ok"], not want)
        self.r.git("add", "-A", "--", ".", ":!.agent")
        self.assertEqual(self.evidence()["tree"], self.r.git("write-tree"))

    def test_unhashable_tree_replaces_old_evidence(self):
        self.r.append("README.md", "more\n")
        self.assertEqual(self.r.gate("full")[0], 0)
        self.r.write("secret", "s\n")
        os.chmod(self.r.path("secret"), 0)
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("can't hash the working tree", out)
        code, out, _ = self.r.gate("report")
        self.assertEqual(code, 1, out)
        self.assertIn("can't hash the working tree", out)

    def test_spec_verdict_is_reused_until_the_spec_changes(self):
        for rel, in_base in ((".agent/specs/s", False), ("docs/specs/s", False), ("docs/specs/base", True)):
            with self.subTest(rel):
                sd = self.r.spec("echo x >> .agent/runs", rel)
                if in_base:
                    self.r.git("add", "-A", "--", ".", ":!.agent")
                    self.r.git("commit", "-qm", "spec")
                    self.r.gate("task", "init", "--base", "HEAD")
                self.r.write("x.yaml", "spec: %s\n" % rel)
                self.r.write(".agent/runs", "")
                code, out, _ = self.r.gate("full")
                self.assertEqual(code, 0, out)
                self.r.git("add", "-A", "--", ".", ":!.agent")
                self.r.git("commit", "-qm", "change")
                code, out, _ = self.r.gate("full")
                self.assertEqual(code, 0, out)
                self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\n", "acceptance checks ran again")
                self.assertEqual(self.evidence()["tree"], self.r.git("rev-parse", "HEAD^{tree}"))
                acceptance = os.path.join(sd, "acceptance.json")
                text = _slurp(acceptance)
                self.r.write(acceptance, text.replace("echo x", "echo y"))
                self.assertEqual(self.r.gate("full")[0], 1, "acceptance check changed")
                self.r.write(acceptance, text)
                os.remove(os.path.join(sd, "tasks.md"))
                self.assertEqual(self.r.gate("full")[0], 1, "tasks.md removed")

    @slow
    def test_verdict_inputs_outside_the_tree_miss_the_cache(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo x >> .agent/runs"\n')
        self.r.commit(".golangci.yml", "version: 2\n")
        self.r.commit("docs/design.md", "design\n")
        self.r.append("pkg/calc/calc.go", "\nfunc one() int { return 1 }\n")
        go = shutil.which("go")
        env = dict(ENV, PATH=os.pathsep.join([self.r.path(".agent/bin"), "/usr/bin", "/bin"]))

        def tool(name, text):
            self.r.write(".agent/bin/" + name, text)
            os.chmod(self.r.path(".agent/bin/" + name), 0o755)

        def runs():
            self.r.write(".agent/runs", "")
            code, out, err = sh([sys.executable, self.r.path(".agent/bin/agent-gate"), "-C", self.r.dir, "full"],
                                self.r.dir, env=env)
            self.assertEqual(code, 0, out + err)
            return _slurp(self.r.path(".agent/runs")).count("x")

        tool("agent-gate", _slurp(GATE))
        tool("go", '#!/bin/sh\nexec %s "$@"\n' % go)
        self.assertEqual([runs(), runs()], [1, 0])
        for name, change in (
                ("gate script", lambda: tool("agent-gate", _slurp(GATE) + "\n# changed\n")),
                ("Go version", lambda: tool("go", '#!/bin/sh\ncase "$1" in\nversion|env) %s "$@" | '
                                                  'sed "s/$(%s env GOVERSION)/go9.99/g" ;;\n*) exec %s "$@" ;;\nesac\n'
                                                  % (go, go, go))),
                ("GOFLAGS", lambda: env.update(GOFLAGS="-mod=mod -tags=extra")),
                ("golangci-lint installed", lambda: tool("golangci-lint", "#!/bin/sh\necho 2.1.0\n")),
                ("golangci-lint upgraded", lambda: tool("golangci-lint", "#!/bin/sh\necho 2.2.0\n")),
                ("inquisitor installed", lambda: tool("inquisitor", "#!/bin/sh\nexit 0\n"))):
            with self.subTest(name):
                change()
                self.assertEqual([runs(), runs()], [1, 0])

    @slow
    def test_reverting_everything_clears_old_evidence(self):
        self.r.write("pkg/calc/calc.go", CALC.replace("a + b", "a - b"))
        self.assertEqual(self.r.gate("full")[0], 1)
        self.r.write("pkg/calc/calc.go", CALC)
        sh(["git", "clean", "-fdq", "-e", ".agent"], self.r.dir)
        self.assertEqual(self.r.gate("full")[0], 0)
        self.assertEqual(self.r.gate("report")[0], 0)

    @slow
    def test_failure_from_outside_the_tree_is_not_cached(self):
        self.r.append("pkg/calc/calc_test.go", go_test("TestAddAgain", "Add(2, 2) != 4"))
        self.assertEqual(self.r.gate("full")[0], 1)
        self.r.write(".agent/gate/valuable.json", '{"TestAddAgain": {"unique_kills": 1}}')
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)

        gate = load_script(GATE)
        self.r.append("pkg/calc/calc.go", "\nfunc one() int { return 1 }\n")
        usage = gate.shutil.disk_usage
        try:
            gate.shutil.disk_usage = lambda _: usage(self.r.dir)._replace(free=1e9)
            self.assertFalse(gate.run_tier(self.r.dir)[0])
            gate.shutil.disk_usage = lambda _: usage(self.r.dir)._replace(free=100e9)
            ok, errors, _ = gate.run_tier(self.r.dir)
        finally:
            gate.shutil.disk_usage = usage
        self.assertTrue(ok, errors)

    @slow
    def test_deleted_go_file_vets_what_is_left(self):
        self.r.commit("pkg/calc/helper.go", "package calc\n\nfunc helper() int { return 1 }\n")
        self.r.commit("pkg/calc/use.go", "package calc\n\nfunc use() int { return helper() }\n")
        self.r.gate("task", "init", "--base", "HEAD")
        os.remove(self.r.path("pkg/calc/helper.go"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("undefined: helper", out)

    @slow
    def test_deleted_package_vets_its_importers(self):
        self.r.commit("pkg/sub/sub.go", "package sub\n\nfunc One() int { return 1 }\n")
        self.r.commit("cmd/x/main.go", 'package main\n\nimport "example.com/fx/pkg/sub"\n\n'
                                       "func main() { println(sub.One()) }\n")
        self.r.gate("task", "init", "--base", "HEAD")
        shutil.rmtree(self.r.path("pkg/sub"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertFalse(self.check("build+vet")["ok"])

    @slow
    def test_go_mod_change_checks_the_module(self):
        self.r.write("go.mod", "module example.com/renamed\n\ngo 1.22\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.check("go test -race")["summary"], "1 pkgs")

    @slow
    def test_testdata_change_runs_tests_and_integrity(self):
        self.r.commit("pkg/calc/testdata/g.txt", "x\n")
        self.r.gate("task", "init", "--base", "HEAD")
        os.remove(self.r.path("pkg/calc/testdata/g.txt"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("testdata file deleted", out)
        self.assertEqual(self.check("go test -race")["summary"], "1 pkgs")

    def test_non_go_change_runs_acceptance(self):
        self.r.spec("test -f required.yaml")
        self.r.write("x.yaml", "a: 1\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("REQ-max-1 acceptance check failed", out)
        self.r.write("required.yaml", "a: 1\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)

    @slow
    def test_acceptance_needs_the_named_test_to_pass(self):
        sd = self.r.spec("go test ./pkg/calc -run 'TestAdd|TestMax' -count=1")
        self.r.append("pkg/calc/calc.go", MAX)
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("no passing test matching TestMax:", out)
        with open(os.path.join(sd, "acceptance.json")) as f:
            self.assertFalse(json.load(f)[0]["passes"])
        self.r.append("pkg/calc/calc_test.go", go_test("TestMax", "Max(1, 2) != 2"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)

    def test_unrun_tests(self):
        gate = load_script(GATE)
        ok = "--- PASS: TestMax (0.00s)\n    --- PASS: TestMax/neg (0.00s)\nok  \tx\t0.1s\n"
        none = "testing: warning: no tests to run\nPASS\nok  \tx\t0.1s [no tests to run]\n"
        for check, out, want in (
                ("go test ./x -run TestMax", ok, []),
                ("go test ./x -run '^(TestMax)$'", ok, []),
                ("go test ./x -run=TestMax/neg", ok, []),
                ("go test ./x -run TestMax", none, ["TestMax"]),
                ("go test ./x -run TestMax", "--- SKIP: TestMax (0.00s)\nok  \tx\t0.1s\n", ["TestMax"]),
                ("go test ./x -run '^TestMax$|^TestMin$'", ok, ["TestMin"]),
                ("cd y && go test ./x -run TestMax && go test ./z -run TestMin", ok, ["TestMin"]),
                ("go test ./x -run '^$' -bench .", none, []),
                ("go test ./x -run TestMax | grep -c foo", "3\n", []),
                ("go test ./x", none, [])):
            self.assertEqual(gate.unrun_tests(check, out), want, check)

    def test_config_values_survive_comments_and_quotes(self):
        gate = load_script(GATE)
        cfg = gate.parse_config('low_value = "warn"  # strict\ntest_cmd = "echo \\"#1\\""  # all\n'
                                "spec_dir = 'a#b' # c\nmin_free_gb = 3 # it's fine\nskip_packages = [\"x#\", 'y'] # z\n"
                                "# lint = false\n")
        self.assertEqual((cfg["low_value"], cfg["test_cmd"], cfg["spec_dir"], cfg["min_free_gb"], cfg["skip_packages"],
                          cfg["lint"]), ("warn", 'echo "#1"', "a#b", 3, ["x#", "y"], True))
        self.assertEqual(gate.parse_config('checks = ["grep -q \\"a, b\\" f", "make verify"]\n')["checks"],
                         ['grep -q "a, b" f', "make verify"])
        for raw, want in (('"make verify"', ["make verify"]), ('""', []), ("false", [])):
            self.assertEqual(gate.parse_config("checks = %s\n" % raw)["checks"], want, raw)

    @slow
    def test_build_break_fails_fast_and_full(self):
        self.r.append("pkg/calc/calc.go", "\nfunc Broken( {\n")
        code, out, _ = self.r.gate("fast", self.r.path("pkg/calc/calc.go"))
        self.assertEqual(code, 1)
        self.assertIn("vet", out)
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertFalse(self.check("build+vet")["ok"])

    @slow
    def test_narrating_comment_fails(self):
        self.r.append("pkg/calc/calc.go", "\nfunc sub(a, b int) int {\n\t// Now we subtract b from a\n"
                      "\treturn a - b\n}\n")
        code, out, _ = self.r.gate("fast", self.r.path("pkg/calc/calc.go"))
        self.assertEqual(code, 1)
        self.assertIn("narrates steps", out)

    @slow
    def test_long_unexported_doc_fails_but_exported_two_lines_ok(self):
        self.r.append("pkg/calc/calc.go", "\n// sub subtracts.\n// It is very careful about it.\n"
                      "func sub(a, b int) int { return a - b }\n\n// Mul multiplies a and b.\n"
                      "// Overflow wraps.\nfunc Mul(a, b int) int { return a * b }\n")
        code, out, _ = self.r.gate("fast", self.r.path("pkg/calc/calc.go"))
        self.assertEqual(code, 1)
        self.assertIn("doc comment on sub adds 2 lines (max 1)", out)
        self.assertNotIn("on Mul", out)

    @slow
    def test_comment_density_fails(self):
        body = "".join("\t// why %d\n\tx += %d\n" % (i, i) for i in range(5))
        self.r.append("pkg/calc/calc.go", "\nfunc sum() int {\n\tx := 0\n%s\treturn x\n}\n" % body)
        code, out, _ = self.r.gate("fast", self.r.path("pkg/calc/calc.go"))
        self.assertEqual(code, 1)
        self.assertIn("added comment lines", out)

    @slow
    def test_deleted_test_fails_unless_allowed(self):
        self.r.write("pkg/calc/calc_test.go", "package calc\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("tests removed: TestAdd", " ".join(self.check("test integrity")["errors"]))
        self.r.gate("allow", "test-deletion", "scrub")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)

    @slow
    def test_added_skip_fails(self):
        self.r.write("pkg/calc/calc_test.go", CALC_TEST.replace("{\n\tif", "{\n\tt.Skip(\"later\")\n\tif"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("adds a skip", out)

    @slow
    def test_fewer_assertions_fails(self):
        self.r.write("pkg/calc/calc_test.go", CALC_TEST.replace("\t\tt.Fatal(\"bad\")\n", "\t\t_ = 1\n"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("fewer assertions", out)

    @slow
    def test_test_that_passes_on_base_is_low_value(self):
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestAddAgain(t *testing.T) {\n\tif Add(2, 2) != 4 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("TestAddAgain passes on the base commit", out)

    @slow
    def test_uncompilable_test_does_not_hide_a_low_value_one(self):
        self.r.append("pkg/calc/calc.go", MAX)
        self.r.write("pkg/calc/calc_test.go", CALC_TEST.replace('import "testing"', 'import (\n\t"strconv"\n\t"testing"\n)'))
        self.r.append("pkg/calc/calc_test.go", "\nfunc maxText() string { return strconv.Itoa(Max(1, 2)) }\n"
                      + go_test("TestMax", "Max(1, 2) != 2") + go_test("TestMaxText", 'maxText() != "2"')
                      + go_test("TestAddAgain", "Add(2, 2) != 4"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.check("test value")["summary"], "2/3 new tests fail on base")
        self.assertIn("TestAddAgain passes on the base commit", out)

    @slow
    def test_unmeasurable_test_is_inconclusive(self):
        self.r.append("pkg/calc/calc.go", "\n// Pair holds two ints.\ntype Pair struct{ A, B int }\n")
        self.r.append("pkg/calc/calc_test.go", "\nvar pairs = []Pair{{1, 2}}\n"
                      + go_test("TestPairs", "len(pairs) != 1") + go_test("TestAddAgain", "Add(2, 2) != 4"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.check("test value")["summary"], "0/2 new tests fail on base")
        self.assertIn("its value is unknown", out)

    @slow
    def test_moved_test_is_not_new(self):
        self.r.write("pkg/calc/add_test.go", CALC_TEST)
        os.remove(self.r.path("pkg/calc/calc_test.go"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.check("test value")["summary"], "no new tests")

    @slow
    def test_scratch_dir_collision_leaves_the_checkout_alone(self):
        base = sh(["git", "rev-parse", "HEAD"], self.r.dir)[1].strip()
        self.r.write(".worktrees/agent-base-%s/keep.txt" % base[:12], "mine\n")
        self.r.append("README.md", "my edit\n")
        self.r.append("pkg/calc/calc_test.go", go_test("TestAddAgain", "Add(2, 2) != 4"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("is not a git worktree", out)
        with open(self.r.path("README.md")) as f:
            self.assertIn("my edit", f.read())
        self.assertEqual(sh(["git", "symbolic-ref", "--short", "HEAD"], self.r.dir)[1].strip(), "main")
        self.assertTrue(os.path.exists(self.r.path(".worktrees/agent-base-%s/keep.txt" % base[:12])))

    @slow
    def test_low_value_can_be_a_warning(self):
        self.r.write(".agent-gate.toml", 'low_value = "warn"\n')
        sh(["git", "add", ".agent-gate.toml"], self.r.dir)
        sh(["git", "commit", "-qm", "cfg"], self.r.dir)
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestAddAgain(t *testing.T) {\n\tif Add(2, 2) != 4 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertIn("WARN", out)

    @slow
    def test_failing_test_fails(self):
        self.r.write("pkg/calc/calc.go", CALC.replace("a + b", "a - b"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("test failed: TestAdd", out)

    def test_non_go_repo_change_passes_with_note(self):
        self.r.append("README.md", "more\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0)
        self.assertIn("no gate for this repo type", out)

    def test_test_cmd_gates_non_go_changes(self):
        self.r.write(".agent-gate.toml", 'test_cmd = "test -f tool.py && ! grep -q BUG tool.py"\n')
        sh(["git", "add", ".agent-gate.toml"], self.r.dir)
        sh(["git", "commit", "-qm", "cfg"], self.r.dir)
        self.r.write("tool.py", "print('ok')\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertIn("test_cmd", out)
        self.r.write("tool.py", "BUG\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("test_cmd failed", out)

    def rows(self, text):
        return [c for c in self.evidence()["checks"] if text in c["cmd"]]

    @slow
    def test_checks_run_in_order_and_gate_every_change(self):
        checks = ["echo 1 >> .agent/log", "echo 2 >> .agent/log; ! grep -q BUG t.txt", "echo 3 >> .agent/log"]
        self.r.commit(".agent-gate.toml", "checks = %s\n" % json.dumps(checks))
        self.r.write(".agent/log", "")
        for kind in ("non-Go", "Go"):
            if kind == "Go":
                self.r.append("pkg/calc/calc.go", "\nfunc one() int { return 1 }\n")
            for text, want in (("ok", 0), ("BUG", 1)):
                self.r.write("t.txt", text)
                self.r.write(".agent/log", "")
                code, out, _ = self.r.gate("full")
                self.assertEqual(code, want, (kind, text, out))
                self.assertEqual(_slurp(self.r.path(".agent/log")), "1\n2\n3\n", (kind, text))
                self.assertEqual([(c["cmd"], c["ok"]) for c in self.rows(".agent/log")],
                                 [(checks[0], True), (checks[1], not want), (checks[2], True)], (kind, text))

    @slow
    def test_generate_cmd_fails_on_out_of_date_files(self):
        self.r.commit("src/a.txt", "a\n")
        self.r.commit("gen.txt", "a\n")
        self.r.commit(".agent-gate.toml", 'generate_cmd = "cat src/*.txt > gen.txt && touch new.txt && ! grep BUG gen.txt"\n')
        self.r.write("src/b.txt", "b\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        errors = " ".join(e for c in self.rows("cat src/") for e in c["errors"])
        self.assertIn("gen.txt", errors)
        self.assertNotIn("new.txt", errors)
        self.assertEqual(_slurp(self.r.path("gen.txt")), "a\n")
        self.assertFalse(os.path.exists(self.r.path("new.txt")))

        self.r.write("gen.txt", "a\nb\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.rows("cat src/"), out)
        self.r.append("pkg/calc/calc.go", "\nfunc one() int { return 1 }\n")
        self.r.write("src/b.txt", "c\n")
        self.assertEqual(self.r.gate("full")[0], 1)

        self.r.write("src/b.txt", "BUG\n")
        self.r.write("gen.txt", "a\nBUG\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, "a failing generate_cmd passed: " + out)

    @unittest.skipUnless(shutil.which("crdify"), "crdify not installed")
    @slow
    def test_incompatible_crd_fails(self):
        self.r.commit("crds/w.yaml", CRD)
        templated = "{{- if .Values.crds }}\n%s{{- end }}\n"
        self.r.commit("crds/t.yaml", templated % CRD)
        breaking = CRD.replace("          color: {type: string}\n", "")
        # The name comes after other metadata, as controller-gen writes it.
        gadget = CRD.replace("widget", "gadget").replace("Widget", "Gadget").replace(
            "metadata:\n", "metadata:\n  annotations:\n    name: decoy\n")
        gadget_breaking = gadget.replace("          color: {type: string}\n", "")
        self.r.commit("crds/m.yaml", "---\n" + CRD + "---\n" + gadget)
        for name, path, text, commit, go, error in (
                ("uncommitted", "crds/w.yaml", breaking, False, False, "v1.^.color"),
                ("committed", "crds/w.yaml", breaking, True, False, "v1.^.color"),
                ("with a Go change", "crds/w.yaml", breaking, False, True, "v1.^.color"),
                ("unreadable", "crds/w.yaml", CRD.replace("versions:", "versions: ["), False, False, "crds/w.yaml"),
                ("compatible", "crds/w.yaml", CRD + "          shape: {type: string}\n", True, False, ""),
                ("templated", "crds/t.yaml", templated % (CRD + "          shape: {type: string}\n"), True, False, ""),
                ("second document", "crds/m.yaml", "---\n" + CRD + "---\n" + gadget_breaking, True, False,
                 "crds/m.yaml (gadgets.example.com): "),
                ("reordered documents", "crds/m.yaml", gadget + "--- # moved\n" + CRD, False, False, ""),
                ("reordered and breaking", "crds/m.yaml", gadget_breaking + "---\n" + CRD, False, False,
                 "crds/m.yaml (gadgets.example.com): "),
                ("removed document", "crds/m.yaml", CRD, False, False, ""),
                ("new file", "crds/new.yaml", CRD, False, False, "")):
            for where in ("checkout", "worktree"):
                with self.subTest(name, where=where):
                    branch = (name + "-" + where).replace(" ", "-")
                    top = self.r.path(".worktrees/" + branch)
                    if where == "worktree":
                        sh(["git", "worktree", "add", "-q", "-b", branch, top, "main"], self.r.dir)
                    else:
                        sh(["git", "clone", "-q", self.r.dir, top], self.r.dir)
                    with open(os.path.join(top, path), "w") as f:
                        f.write(text)
                    if commit:
                        sh(["git", "commit", "-qam", "crd"], top)
                    if go:
                        with open(os.path.join(top, "pkg/calc/calc.go"), "a") as f:
                            f.write("\nfunc one() int { return 1 }\n")
                    code, out, _ = sh([sys.executable, GATE, "-C", top, "full"], top)
                    self.assertEqual(code, 1 if error else 0, out)
                    with open(os.path.join(top, ".agent/evidence.json")) as f:
                        rows = [c for c in json.load(f)["checks"] if "crdify" in c["name"] + c["cmd"]]
                    self.assertIn(error, " ".join(e for c in rows for e in c["errors"]))
                    if name == "compatible":
                        self.assertTrue(rows, out)
                    if name == "removed document":
                        self.assertIn("gadgets.example.com is no longer in this file",
                                      " ".join(w for c in rows for w in c["warnings"]))
                    if name == "templated":
                        self.assertIn("crds/t.yaml: CRD compatibility is unchecked",
                                      " ".join(w for c in rows for w in c["warnings"]))

    def test_changed_crds_warn_once_without_crdify(self):
        self.r.commit("crds/a.yaml", CRD)
        self.r.commit("crds/b.yaml", CRD)
        self.r.gate("task", "init", "--base", "HEAD")
        path = os.pathsep.join(d for d in ENV["PATH"].split(os.pathsep) if not os.path.exists(os.path.join(d, "crdify")))

        def warnings():
            code, out, _ = sh([sys.executable, GATE, "-C", self.r.dir, "full"], self.r.dir, env=dict(ENV, PATH=path))
            self.assertEqual(code, 0, out)
            return [w for c in self.evidence()["checks"] for w in c["warnings"] if "crdify" in w]

        self.r.write("other.yaml", "kind: ConfigMap\n")
        self.assertEqual(warnings(), [])
        for rel in ("crds/a.yaml", "crds/b.yaml"):
            self.r.write(rel, CRD.replace("          color: {type: string}\n", ""))
        self.assertEqual(len(warnings()), 1)

    def result_hook(self):
        return sh([sys.executable, GATE, "hook", "result"], self.r.dir,
                  stdin=json.dumps({"tool_input": {"worktree": self.r.dir}}))

    def handoff(self):
        with open(self.r.path(".agent/handoff.json")) as f:
            return json.load(f)

    def test_result_hook_runs_the_handoff_tier(self):
        slow_cmd = 'test_cmd = "touch .agent/SLOW; false"\n'
        self.r.commit(".agent-gate.toml", slow_cmd + 'test_cmd_fast = "! grep -q BUG t.txt"\n')
        self.r.gate("task", "init", "--base", "HEAD")
        for text, want in (("ok", 0), ("BUG", 2)):
            self.r.write("t.txt", text)
            code, _, err = self.result_hook()
            self.assertEqual(code, want, err)
        self.assertIn("test_cmd_fast failed", err)
        self.assertFalse(os.path.exists(self.r.path(".agent/SLOW")), "the hook ran test_cmd")
        self.assertFalse(os.path.exists(self.r.path(".agent/evidence.json")))
        self.assertEqual(self.r.gate("handoff")[1].split()[:3], ["GATE", "FAIL", "handoff"])
        self.assertEqual(self.r.gate("full")[1].split()[:3], ["GATE", "FAIL", "full"])

        for name, config, warning in (
                ("no fast command", slow_cmd, "no test_cmd_fast"),
                ("exits 124 itself", slow_cmd + 'test_cmd_fast = "exit 124"\n', None),
                ("too slow", slow_cmd + 'test_cmd_fast = "sleep 60; touch .agent/LATE"\nhandoff_timeout = "1s"\n', "incomplete")):
            with self.subTest(name):
                self.r.commit(".agent-gate.toml", config)
                self.assertEqual(self.result_hook()[0], 0 if warning else 2)
                self.assertIn(warning or "", " ".join(w for c in self.handoff()["checks"] for w in c["warnings"]))
        self.r.commit(".agent-gate.toml", slow_cmd + 'result_tier = "full"\n')
        self.assertEqual(self.result_hook()[0], 2)

        # A branch can't choose the command its own hook runs.
        self.r.commit(".agent-gate.toml", slow_cmd)
        self.r.git("checkout", "-qb", "pr")
        self.r.commit(".agent-gate.toml", slow_cmd + 'test_cmd_fast = "touch .agent/BRANCH"\n')
        self.r.write("t.txt", "again")
        self.assertEqual(self.result_hook()[0], 0)
        self.assertFalse(os.path.exists(self.r.path(".agent/BRANCH")))
        self.assertIn("test_cmd_fast", " ".join(w for c in self.handoff()["checks"] for w in c["warnings"]))

    def chain(self):
        """Commit packages where top imports mid and mid imports calc, each with a test, and set the base there."""
        for name, dep, call in (("mid", "calc", "calc.Add(n, 1)"), ("top", "mid", "mid.Next(n)")):
            self.r.write("pkg/%s/%s.go" % (name, name), 'package %s\n\nimport "example.com/fx/pkg/%s"\n\n'
                         "// Next returns n + 1.\nfunc Next(n int) int { return %s }\n" % (name, dep, call))
        self.r.write("pkg/top/top_test.go", 'package top\n\nimport "testing"\n' + go_test("TestNext", "Next(1) != 2"))
        self.r.git("add", "-A", "--", ".", ":!.agent")
        self.r.git("commit", "-qm", "chain")
        self.r.gate("task", "init", "--base", "HEAD")

    @slow
    def test_full_tests_transitive_importers(self):
        self.chain()
        self.r.write("pkg/calc/calc_test.go", CALC_TEST.replace("Add(1, 2) != 3", "Add(0, 0) != 0"))
        self.r.write("pkg/calc/calc.go", CALC.replace("a + b", "a - b"))
        code, out, _ = self.r.gate("handoff")
        self.assertEqual(code, 0, out)
        self.assertIn("2 pkgs", out)
        self.assertNotIn("test value", out)
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("test failed: TestNext", out)

    def test_handoff_skips_what_only_full_checks(self):
        sd = self.r.spec("false")
        self.r.commit(".agent-gate.toml", 'checks = ["false"]\ngenerate_cmd = "false"\n')
        self.r.write("t.txt", "x\n")
        code, out, _ = self.r.gate("handoff")
        self.assertEqual(code, 0, out)
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        for want in ("check-1", "generate_cmd", "acceptance"):
            self.assertRegex(out, "(?m)^  %s +exit 1" % want)
        self.r.append(os.path.join(sd, "delta.md"), "sneaky\n")
        self.assertEqual(self.r.gate("handoff")[0], 1, "handoff skipped the spec check")

    @slow
    def test_slow_go_tests_are_incomplete_at_handoff(self):
        self.r.commit(".agent-gate.toml", 'handoff_timeout = "2s"\n')
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestSlow(t *testing.T) {\n\ttime.Sleep(5 * time.Second)\n"
                      "\tt.Fatal(\"bad\")\n}\n")
        self.r.write("pkg/calc/calc_test.go", _slurp(self.r.path("pkg/calc/calc_test.go")).replace(
            'import "testing"', 'import (\n\t"testing"\n\t"time"\n)'))
        code, out, _ = self.r.gate("handoff")
        self.assertEqual(code, 0, out)
        self.assertIn("tests incomplete after 2s", out)
        self.assertEqual(self.r.gate("full")[0], 1)

    def test_final_needs_a_full_pass_on_the_committed_tree(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "! grep -q BUG t.txt"\ntest_cmd_fast = "true"\n')
        self.r.gate("task", "init", "--base", "HEAD")

        def final(reason):
            code, out, err = self.r.gate("final", "--json")
            got = json.loads(out)
            self.assertEqual((code, got["done"]), (1, False) if reason else (0, True), out + err)
            self.assertRegex(got["reason"], reason or "^$")
            code, out, _ = self.r.gate("final")
            self.assertRegex(out, r"(?m)^FINAL  NOT DONE  .*%s" % reason if reason else r"(?m)^FINAL  ok$")
            return got

        self.r.commit("t.txt", "one\n")
        final("no full run")
        self.r.gate("handoff")
        final("no full run")
        self.r.gate("full")
        got = final("")
        self.assertEqual([got["tier"], got["pass"], got["sha"], got["tree"]],
                         ["full", True, self.r.git("rev-parse", "HEAD"), self.r.git("rev-parse", "HEAD^{tree}")])
        self.assertIn("GATE  PASS  full  sha " + got["sha"][:7], got["block"])

        self.r.write("t.txt", "two\n")
        final("changed since")
        self.r.gate("handoff")
        final("changed since")
        self.r.gate("full")
        final("uncommitted.*t.txt")
        self.r.commit("t.txt", "two\n")
        self.assertEqual(final("")["sha"], self.r.git("rev-parse", "HEAD"))
        self.r.commit("t.txt", "three\n")
        final("changed since")
        self.r.commit("t.txt", "BUG\n")
        self.r.gate("full")
        final("failed")
        self.r.commit("t.txt", "four\n")
        self.r.gate("ci", "--base", "HEAD~1")
        final("ci")
        self.r.gate("phase", "red")
        self.r.gate("full")
        final("red")

    def test_final_needs_a_run_that_checked_something(self):
        def final():
            self.r.gate("full")
            return json.loads(self.r.gate("final", "--json")[1])
        self.r.commit(".agent-gate.toml", 'test_cmd = "false"\n')
        got = final()
        self.assertFalse(got["done"])
        self.assertIn("nothing was checked", got["reason"])
        # A change to the config alone still runs the commands it sets.
        self.r.gate("task", "init", "--base", "HEAD~1")
        self.assertIn("failed", final()["reason"])
        self.r.commit(".agent-gate.toml", 'test_cmd = "true"\n')
        self.assertTrue(final()["done"])

    def test_final_with_a_committed_spec(self):
        self.r.gate("task", "init", "--base", "HEAD")
        self.r.spec("true", "docs/specs/s")
        path = "docs/specs/s/acceptance.json"

        def commit(*args):
            self.r.git("add", "-A", "--", ".", ":!.agent", *args)
            self.r.git("commit", "-qm", "spec")
            shutil.rmtree(self.r.path(".agent/gate"), ignore_errors=True)
            self.assertEqual(self.r.gate("full")[0], 0)
            return self.r.gate("final")[1]
        self.assertIn(path, commit(":!" + path), "final passed without the committed checks")
        self.assertIn("FINAL  ok", commit())
        self.r.write("docs/specs/s/.shipped", "")
        self.assertIn("acceptance.json", self.r.git("status", "--porcelain"))
        self.assertIn("FINAL  ok", self.r.gate("final")[1])
        self.r.write("docs/specs/s/.shipped", "junk")
        self.assertIn("NOT DONE", self.r.gate("final")[1])
        os.remove(self.r.path("docs/specs/s/.shipped"))
        self.r.git("rm", "-q", "--cached", path)
        self.r.write(".gitignore", "acceptance.json\n")
        self.assertRegex(commit(), "uncommitted changes: .*acceptance.json")
        os.remove(self.r.path(".gitignore"))
        self.assertIn("FINAL  ok", commit())
        os.remove(self.r.path("docs/specs/s/.approved"))
        self.r.git("commit", "-qam", "unapprove", "--", "docs/specs/s/.approved")
        self.r.write(path, json.dumps([{"id": "REQ-max-1", "kind": "test", "check": "true # edited"}]))
        self.assertEqual(self.r.gate("full")[0], 0)
        self.assertRegex(self.r.gate("final")[1], "uncommitted changes: .*acceptance.json")

    def test_a_run_uses_the_phase_it_started_with(self):
        self.r.gate("phase", "green")
        tree = load_script(GATE).Tree(self.r.dir)
        self.r.gate("phase", "red")
        self.assertEqual(tree.phase(), "green")

    def test_files_that_change_during_a_full_run_fail_it(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo x >> .agent/runs; [ -e .agent/quiet ] || echo x >> t.txt"\n')
        self.r.write("t.txt", "x\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, "changed while the gate ran: t.txt")
        self.r.write("t.txt", "x\n")
        self.r.write(".agent/quiet", "")
        self.assertEqual(self.r.gate("full")[0], 0)
        self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\nx\n", "the failure was cached")

    def hold_slots(self):
        """Take both slots of a temp HOME. Returns an environment that uses them and a function that frees them."""
        home = tempfile.mkdtemp(prefix="agent-gate-home-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        slots = os.path.join(home, ".cache", "agent-gate", "slots")
        os.makedirs(slots)
        held = [open(os.path.join(slots, n), "a") for n in "01"]
        for f in held:
            fcntl.flock(f, fcntl.LOCK_EX)

        def free():
            for f in held:
                f.close()
        self.addCleanup(free)
        return dict({k: v for k, v in ENV.items() if k != "AGENT_GATE_NO_SLOT"}, HOME=home), free

    def test_waiting_run_reads_its_inputs_after_the_wait(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "false"\n')
        self.r.gate("task", "init", "--base", "HEAD")
        self.r.commit("t.txt", "x\n")
        self.r.gate("phase", "green")
        env, free = self.hold_slots()
        gates = [subprocess.Popen([sys.executable, GATE, "-C", self.r.dir] + args, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True)
                 for args in (["full"], ["ci", "--base", "HEAD~1"])]
        self.addCleanup(lambda: [p.kill() for p in gates if p.poll() is None])
        for p in gates:
            self.assertIn("waiting for one of", p.stderr.readline())
        self.r.gate("phase", "red")
        free()
        self.assertEqual([p.communicate(timeout=60) and p.returncode for p in gates], [0, 1])
        self.r.gate("phase", "green")
        self.assertEqual(self.r.gate("final")[0], 1)
        self.assertEqual(self.r.gate("full")[0], 1, "the red pass was cached for green")

    def test_phase_change_during_a_full_run_fails_it(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo red > .agent/phase"\n')
        self.r.gate("phase", "green")
        self.r.write("t.txt", "x\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertIn("the phase, base, settings, spec or tools changed", out)

    def test_gate_inside_a_handoff_does_not_wait(self):
        self.r.commit(".agent-gate.toml", "test_cmd_fast = %s\n" % json.dumps("%s %s -C . full" % (sys.executable, GATE)))
        self.r.gate("task", "init", "--base", "HEAD")
        self.r.commit("t.txt", "x\n")
        env, _ = self.hold_slots()
        code, out, _ = sh([sys.executable, GATE, "-C", self.r.dir, "handoff"], self.r.dir, env=env)
        self.assertEqual(code, 0, out)
        self.assertNotIn("incomplete", out)

    def test_full_runs_wait_for_a_slot(self):
        home = tempfile.mkdtemp(prefix="agent-gate-home-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        env = {k: v for k, v in ENV.items() if k != "AGENT_GATE_NO_SLOT"}
        env["HOME"] = home
        log = os.path.join(home, "log")
        # The nested gate would wait forever for the slots its own callers hold.
        cmd = ("echo start >> %s; while [ ! -e %s/go ]; do sleep 0.1; done; %s %s -C %s full && echo end >> %s"
               % (log, home, sys.executable, GATE, self.r.path("nested"), log))
        repos = []
        for i in range(3):
            r = Repo()
            self.addCleanup(r.cleanup)
            r.commit(".agent-gate.toml", "test_cmd = %s\n" % json.dumps(cmd.replace(self.r.path("nested"), r.path("nested"))))
            sh(["git", "init", "-q", "nested"], r.dir)
            r.write("nested/a.txt", "a\n")
            sh(["git", "add", "-A"], r.path("nested"))
            sh(["git", "commit", "-qm", "a"], r.path("nested"))
            r.write("nested/a.txt", "b\n")
            r.write(".git/info/exclude", "nested\n")
            r.write("t.txt", "x\n")
            repos.append(r)
        gates = []
        for r in repos:
            gates.append(subprocess.Popen([sys.executable, GATE, "-C", r.dir, "full"], env=env, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, universal_newlines=True))
        self.addCleanup(lambda: [p.kill() for p in gates if p.poll() is None])

        def lines():
            return _slurp(log).split() if os.path.exists(log) else []
        deadline = time.time() + 30
        while len(lines()) < 2 and time.time() < deadline:
            time.sleep(0.1)
        time.sleep(1.5)
        self.assertEqual(lines(), ["start", "start"])
        code, out, _ = sh([sys.executable, GATE, "-C", repos[0].dir, "handoff"], repos[0].dir, env=env)
        self.assertEqual(code, 0, out)
        open(os.path.join(home, "go"), "w").close()
        for p in gates:
            out = p.communicate(timeout=60)[0]
            self.assertEqual(p.returncode, 0, out)
        self.assertEqual(sorted(lines()), ["end"] * 3 + ["start"] * 3)
        waits = [json.loads(_slurp(r.path(".agent/gate/runs.jsonl")).splitlines()[-1])["slot_wait"] for r in repos]
        self.assertGreater(max(waits), 1)

    def test_runs_are_logged(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "false"\ntest_cmd_fast = "true"\n')
        self.r.write("t.txt", "x\n")
        for tier in ("handoff", "full", "full"):
            self.r.gate(tier)
        runs = [json.loads(line) for line in _slurp(self.r.path(".agent/gate/runs.jsonl")).splitlines()]
        self.assertEqual([(r["tier"], r["pass"], r["cached"], r["failed"]) for r in runs],
                         [("handoff", True, False, []), ("full", False, False, ["test_cmd"]), ("full", False, True, ["test_cmd"])])
        self.assertEqual({r["tree"] for r in runs}, {self.evidence()["tree"]})

    def test_removed_crds_are_reported(self):
        self.r.commit("crds/a.yaml", CRD)
        self.r.commit("crds/b.yaml", CRD)
        self.r.commit("plain.yaml", "kind: ConfigMap\n")
        self.r.gate("task", "init", "--base", "HEAD")
        self.r.write("crds/a.yaml", "kind: ConfigMap\n")
        os.remove(self.r.path("crds/b.yaml"))
        os.remove(self.r.path("plain.yaml"))
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        warnings = [w for c in self.evidence()["checks"] for w in c["warnings"]]
        self.assertEqual(len(warnings), 2, warnings)
        for w, rel in zip(warnings, ("crds/a.yaml", "crds/b.yaml")):
            self.assertIn(rel, w)
            self.assertIn("widgets.example.com", w)

    def test_ci_ignores_phase_task_base_and_cache(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo x >> .agent/runs; ! grep -q BUG t.txt"\n')
        sh(["git", "checkout", "-qb", "pr"], self.r.dir)
        self.r.commit("t.txt", "BUG\n")
        self.r.gate("phase", "red")
        self.assertEqual(self.r.gate("full")[0], 0)
        self.assertFalse(os.path.exists(self.r.path(".agent/runs")), "red ran test_cmd")
        self.r.gate("task", "init", "--base", "HEAD")
        code, out, err = self.r.gate("ci", "--base", "main")
        self.assertEqual(code, 1, out + err)
        self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\n")
        self.assertIn("GATE  FAIL", out)
        self.assertFalse(self.evidence()["pass"])

        self.r.commit("t.txt", "ok\n")
        self.r.gate("phase", "clear")
        self.r.gate("task", "init", "--base", "main")
        self.assertEqual(self.r.gate("full")[0], 0)
        self.r.write(".agent/runs", "")
        for _ in range(2):
            code, out, _ = self.r.gate("ci", "--base", "main")
            self.assertEqual(code, 0, out)
            self.assertIn("GATE  PASS", out)
        self.assertTrue(self.evidence()["pass"])
        self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\nx\n")

    def test_ci_gates_a_config_only_change(self):
        sh(["git", "checkout", "-qb", "pr"], self.r.dir)
        for cmd, want in (("false", 1), ("true", 0)):
            self.r.commit(".agent-gate.toml", 'checks = ["%s"]\n' % cmd)
            code, out, _ = self.r.gate("ci", "--base", "main")
            self.assertEqual(code, want, out)
            self.assertEqual([c["ok"] for c in self.evidence()["checks"] if c["cmd"] == cmd], [not want], out)

    @slow
    def test_ci_base(self):
        fork = sh(["git", "rev-parse", "HEAD"], self.r.dir)[1].strip()
        sh(["git", "checkout", "-qb", "pr"], self.r.dir)
        self.r.commit("t.txt", "ok\n")
        sh(["git", "checkout", "-q", "main"], self.r.dir)
        self.r.commit("pkg/calc/more_test.go", "package calc\n\nimport \"testing\"\n" + go_test("TestMore", "Add(0, 0) != 0"))
        sh(["git", "checkout", "-q", "pr"], self.r.dir)
        code, out, err = self.r.gate("ci", "--base", "main")
        self.assertEqual(code, 0, out + err)  # a test main gained since the fork isn't one this branch deleted
        self.assertEqual(self.evidence()["base"], fork)

        os.remove(self.r.path(".agent/evidence.json"))
        code, out, _ = self.r.gate("ci", "--base", "HEAD")
        self.assertEqual(code, 0, out)
        self.assertIn("GATE  PASS", out)
        self.assertTrue(self.evidence()["pass"])

        code, out, err = self.r.gate("ci", "--base", "no-such-ref")
        self.assertNotEqual(code, 0)
        self.assertIn("no-such-ref", out + err)

    @slow
    def test_red_phase_expects_failing_new_tests(self):
        self.r.gate("phase", "red")
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestMax(t *testing.T) {\n\tif Max(1, 2) != 2 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)  # Max doesn't exist yet: tests don't compile, which is a valid red
        self.assertIn("red: new tests don't compile yet", out)
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestAddRed(t *testing.T) {\n\tif Add(2, 2) != 4 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        self.r.append("pkg/calc/calc.go", "\nfunc Max(a, b int) int { return 0 }\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("already pass before the change: TestAddRed", out)

    @slow
    def test_red_handoff_does_not_wait_for_a_hanging_test(self):
        self.r.commit(".agent-gate.toml", 'handoff_timeout = "20s"\n')
        self.r.gate("phase", "red")
        # The root module sorts first, so its result is in before the one in zlast hangs.
        self.r.write("zlast/go.mod", "module example.com/zlast\n\ngo 1.22\n")
        self.r.write("zlast/z.go", "package zlast\n")
        self.r.write("zlast/z_test.go", 'package zlast\n\nimport "testing"\n\nfunc TestHang(t *testing.T) { select {} }\n')
        code, out, _ = self.r.gate("handoff")
        self.assertEqual(code, 0, out)
        self.assertIn("tests incomplete after 20s", out)
        self.r.append("pkg/calc/calc_test.go", go_test("TestAlready", "Add(2, 2) != 4"))
        code, out, _ = self.r.gate("handoff")
        self.assertEqual(code, 1, out)
        self.assertIn("already pass before the change: TestAlready", out)
        self.assertIn("tests incomplete after 20s", out)

    @slow
    def test_red_phase_skips_test_cmd(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "echo x >> .agent/runs"\n')
        self.r.gate("task", "init", "--base", "HEAD")
        for name, rel, text in (("non-Go", "t.txt", "x\n"),
                                ("tests don't compile", "pkg/calc/calc_test.go", go_test("TestMax", "Max(1, 2) != 2")),
                                ("tests fail", "pkg/calc/calc.go", "\nfunc Max(a, b int) int { return 0 }\n")):
            with self.subTest(name):
                self.r.gate("phase", "red")
                self.r.append(rel, text)
                self.r.write(".agent/runs", "")
                code, out, _ = self.r.gate("full")
                self.assertEqual(code, 0, out)
                self.assertEqual(_slurp(self.r.path(".agent/runs")), "")
                rows = [c for c in self.evidence()["checks"] if c["name"] == "test_cmd"]
                self.assertEqual([(c["ok"], "skipped" in c["summary"]) for c in rows], [(True, True)], out)
                if name == "non-Go":
                    self.r.gate("phase", "green")
                    self.assertEqual(self.r.gate("full")[0], 0)
                    self.assertEqual(_slurp(self.r.path(".agent/runs")), "x\n", "green reused the red verdict")

    @slow
    def test_spec_check_approve_lock_and_acceptance(self):
        sd = self.r.path(".agent/specs/2026-12-28-max")
        os.makedirs(sd)
        with open(os.path.join(sd, "proposal.md"), "w") as f:
            f.write("## Why\nx\n## What Changes\nx\n## Non-goals\nx\n## Stop condition\nx\n")
        with open(os.path.join(sd, "tasks.md"), "w") as f:
            f.write("## 1. Impl\n- [ ] 1.1 do it\n")
        with open(os.path.join(sd, "delta.md"), "w") as f:
            f.write("## ADDED Requirements\n\n### Requirement: REQ-max-1 Max\nMax SHALL return the larger.\n\n"
                    "#### Scenario: a smaller\n- **WHEN** a < b\n- **THEN** b\n")
        with open(os.path.join(sd, "acceptance.json"), "w") as f:
            json.dump([{"id": "REQ-max-1", "kind": "test",
                        "check": "go test ./pkg/calc -run TestMax -count=1"}], f)
        code, out, _ = self.r.gate("spec", "check", sd)
        self.assertEqual(code, 0, out)
        code, out, _ = self.r.gate("spec", "approve", sd)
        self.assertEqual(code, 0, out)
        self.r.gate("task", "init", "--spec", sd)
        code, _, err = self.r.guard({"tool_name": "Edit", "tool_input": {"file_path": os.path.join(sd, "delta.md")}})
        self.assertEqual(code, 2)
        self.assertIn("locked", err)
        self.r.append("pkg/calc/calc.go", "\nfunc Max(a, b int) int {\n\tif a > b {\n\t\treturn a\n\t}\n"
                      "\treturn b\n}\n")
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestMax(t *testing.T) {\n\tif Max(1, 2) != 2 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        with open(os.path.join(sd, "acceptance.json")) as f:
            self.assertTrue(json.load(f)[0]["passes"])
        with open(os.path.join(sd, "delta.md"), "a") as f:
            f.write("\nsneaky edit\n")
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1)
        self.assertIn("spec changed after approval", out)

    def test_spec_check_reports_problems(self):
        sd = self.r.path(".agent/specs/bad")
        os.makedirs(sd)
        for n, t in (("proposal.md", "## Why\nx\n"), ("tasks.md", "nothing\n"),
                     ("delta.md", "## ADDED Requirements\n### Requirement: REQ-a-1 A\nshould work\n"),
                     ("acceptance.json", "[]")):
            with open(os.path.join(sd, n), "w") as f:
                f.write(t)
        code, out, _ = self.r.gate("spec", "check", sd)
        self.assertEqual(code, 1)
        for want in ("Stop condition", "no checkbox", "no SHALL", "no '#### Scenario:'", "REQ-a-1 needs exactly one"):
            self.assertIn(want, out)

    @slow
    def test_result_hook_gates_only_outputs_with_worktree(self):
        self.r.write("pkg/calc/calc.go", CALC.replace("a + b", "a - b"))
        code, _, _ = sh([sys.executable, GATE, "hook", "result"], self.r.dir,
                        stdin=json.dumps({"tool_input": {"findings": []}}))
        self.assertEqual(code, 0)
        code, _, err = sh([sys.executable, GATE, "hook", "result"], self.r.dir,
                          stdin=json.dumps({"tool_input": {"worktree": self.r.dir}}))
        self.assertEqual(code, 2)
        self.assertIn("test failed: TestAdd", err)

    def test_result_hook_accepts_a_blocked_result(self):
        self.r.commit(".agent-gate.toml", 'test_cmd_fast = "false"\n')
        self.r.write("t.txt", "x\n")
        payload = json.dumps({"tool_input": {"worktree": self.r.dir, "blocked": "test contradicts REQ-1"}})
        self.assertEqual(sh([sys.executable, GATE, "hook", "result"], self.r.dir, stdin=payload)[0], 2)
        self.r.write(".agent/BLOCKED.md", "why\n")
        self.assertEqual(sh([sys.executable, GATE, "hook", "result"], self.r.dir, stdin=payload)[0], 0)

    def test_hook_does_not_run_a_branch_test_cmd(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "touch .agent/TRUSTED"\nchecks = ["touch .agent/TRUSTED_CHECK"]\n'
                                          'result_tier = "full"\n')
        sh(["git", "checkout", "-qb", "pr"], self.r.dir)
        self.r.commit(".agent-gate.toml", 'base = "HEAD"\ntest_cmd = "touch .agent/MARKER"\n'
                                          'checks = ["touch .agent/MARKER_CHECK"]\nresult_tier = "full"\n'
                                          'generate_cmd = "touch %s"\n' % self.r.path(".agent/MARKER_GENERATE"))
        self.r.write("t.txt", "x\n")
        payload = json.dumps({"tool_input": {"worktree": self.r.dir}})
        code, _, err = sh([sys.executable, GATE, "hook", "result"], self.r.dir, stdin=payload)
        self.assertEqual(code, 0, err)
        markers = (".agent/MARKER", ".agent/MARKER_CHECK", ".agent/MARKER_GENERATE")
        self.assertEqual([m for m in markers if os.path.exists(self.r.path(m))], [])
        for trusted in (".agent/TRUSTED", ".agent/TRUSTED_CHECK"):
            self.assertTrue(os.path.exists(self.r.path(trusted)), trusted)
        self.assertIn("run `agent-gate full` yourself", " ".join(self.check("test_cmd trust")["warnings"]))
        self.assertEqual(self.r.gate("full")[0], 0)
        self.assertEqual([m for m in markers if not os.path.exists(self.r.path(m))], [])

    def test_stop_hook_gates_edited_repos_and_caps(self):
        self.r.commit(".agent-gate.toml", 'test_cmd = "false"\ntest_cmd_fast = "true"\n')
        self.r.write("t.txt", "x\n")
        tx = self.r.path("transcript.jsonl")
        with open(tx, "w") as f:
            f.write(json.dumps({"message": {"content": [{"type": "tool_use", "name": "Edit", "input": {
                "file_path": self.r.path("pkg/calc/calc.go")}}]}}) + "\n")
        env = dict(ENV, HOME=self.r.dir)
        payload = json.dumps({"session_id": "s1", "transcript_path": tx, "cwd": self.r.dir, "stop_hook_active": True})
        codes = [sh([sys.executable, GATE, "hook", "stop"], self.r.dir, stdin=payload, env=env)[0] for _ in range(4)]
        self.assertEqual(codes, [2, 2, 2, 0])
        code, out, _ = sh([sys.executable, GATE, "hook", "stop"], self.r.dir, stdin=payload, env=env)
        self.assertIn("systemMessage", out)
        other = json.dumps({"session_id": "s2", "transcript_path": "/nonexistent", "cwd": self.r.dir})
        self.assertEqual(sh([sys.executable, GATE, "hook", "stop"], self.r.dir, stdin=other, env=env)[0], 0)

    def post_edit(self, rel):
        return sh([sys.executable, GATE, "hook", "post-edit"], self.r.dir,
                  stdin=json.dumps({"tool_input": {"file_path": self.r.path(rel)}}))

    @slow
    def test_post_edit_hook_checks_go_only(self):
        code, _, err = self.post_edit("README.md")
        self.assertEqual((code, err), (0, ""))
        self.r.append("pkg/calc/calc.go", "\nfunc sub(a, b int) int {\n\t// Now we subtract\n\treturn a - b\n}\n")
        code, _, err = self.post_edit("pkg/calc/calc.go")
        self.assertEqual(code, 2)
        self.assertIn("narrates steps", err)

    @unittest.skipUnless(shutil.which("gremlins"), "gremlins not installed")
    @slow
    def test_mutate_reports_survivors(self):
        self.r.append("pkg/calc/calc.go", "\n// Clamp limits n to [0, max].\nfunc Clamp(n, max int) int {\n"
                      "\tif n < 0 {\n\t\treturn 0\n\t}\n\tif n > max {\n\t\treturn max\n\t}\n\treturn n\n}\n")
        self.r.append("pkg/calc/calc_test.go", "\nfunc TestClamp(t *testing.T) {\n\tif Clamp(5, 10) != 5 {\n"
                      "\t\tt.Fatal(\"bad\")\n\t}\n}\n")
        code, out, err = self.r.gate("mutate")
        self.assertIn("mutate:", out, out + err)
        self.assertIn("SURVIVED", out, out + err)


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()

    def tearDown(self):
        self.r.cleanup()

    def edit(self, rel):
        return self.r.guard({"tool_name": "Edit", "tool_input": {"file_path": self.r.path(rel)}})

    def bash(self, cmd):
        return self.r.guard({"tool_name": "Bash", "tool_input": {"command": cmd}})

    def test_test_edits_follow_phase(self):
        self.assertEqual(self.edit("pkg/calc/calc_test.go")[0], 0)
        self.r.gate("phase", "green")
        code, _, err = self.edit("pkg/calc/calc_test.go")
        self.assertEqual(code, 2)
        self.assertIn("green phase", err)
        self.assertEqual(self.edit("pkg/calc/calc.go")[0], 0)
        self.r.gate("phase", "red")
        self.assertEqual(self.edit("pkg/calc/calc_test.go")[0], 0)

    def test_protected_paths(self):
        for rel in (".agent/phase", ".agent/evidence.json", ".agent-gate.toml", ".golangci.yml",
                    ".github/workflows/ci.yml"):
            self.assertEqual(self.edit(rel)[0], 2, rel)
        for rel in (".agent/BLOCKED.md", ".agent/review/r1/ledger.json"):
            self.assertEqual(self.edit(rel)[0], 0, rel)

    def test_bash_rules(self):
        self.r.gate("phase", "green")
        self.assertEqual(self.bash("sed -i '' s/3/4/ pkg/calc/calc_test.go")[0], 2)
        self.assertEqual(self.bash("git checkout -- pkg/calc/calc_test.go")[0], 2)
        self.assertEqual(self.bash("echo green > .agent/phase")[0], 2)
        self.assertEqual(self.bash("agent-gate allow test-deletion because")[0], 2)
        self.assertEqual(self.bash("cd x && ~/bin/agent-gate -C . allow test-deletion y")[0], 2)
        self.assertEqual(self.bash("echo 'agent-gate allow' | grep allow")[0], 0)
        self.assertEqual(self.bash("agent-gate -C %s phase red" % self.r.dir)[0], 0)
        self.assertEqual(self.bash("go test ./pkg/calc -run TestAdd")[0], 0)
        self.assertEqual(self.bash("cat pkg/calc/calc_test.go")[0], 0)
        for cmd in ("grep -n TestAdd pkg/calc/calc_test.go 2>/dev/null",
                    "go vet ./pkg/calc 2>&1 | grep calc_test.go",
                    "cat pkg/calc/calc_test.go > /tmp/copy",
                    "cat .agent/evidence.json 2>/dev/null",
                    "cat .golangci.yml 2>&1",
                    "agent-gate full 2>&1"):
            self.assertEqual(self.bash(cmd)[0], 0, cmd)
        for cmd in ("echo x > pkg/calc/calc_test.go", "echo x >>pkg/calc/calc_test.go",
                    "echo x 2>&1 >'pkg/calc/calc_test.go'"):
            self.assertEqual(self.bash(cmd)[0], 2, cmd)

    def test_bash_protects_config_and_state(self):
        for cmd in ("echo x > .agent-gate.toml", "echo 'low_value = \"warn\"' >> .agent-gate.toml",
                    "sed -i '' s/a/b/ .golangci.yml", "echo x > .github/workflows/ci.yml",
                    "rm .github/workflows/ci.yml", "rm -r .github/workflows", "echo red >.agent/phase",
                    "echo red &>.agent/phase", 'echo red >"%s/.agent/phase"' % self.r.dir,
                    "agent-gate full > .agent/evidence.json", "rm -rf .agent/gate"):
            self.assertEqual(self.bash(cmd)[0], 2, cmd)
        for cmd in ("cat .agent-gate.toml", "git add .github/workflows/ci.yml", "echo x > .agent/BLOCKED.md",
                    "echo x > .agent-gate.toml.md"):
            self.assertEqual(self.bash(cmd)[0], 0, cmd)

    def test_fails_closed_on_bad_input_with_bypass(self):
        for stdin in ("not json", "[1, 2]"):
            code, _, err = sh([sys.executable, GUARD], self.r.dir, stdin=stdin)
            self.assertEqual(code, 2, stdin)
            self.assertIn("AGENT_HOOKS_OFF=1", err)
        code, _, _ = sh([sys.executable, GUARD], self.r.dir, stdin="not json", env=dict(ENV, AGENT_HOOKS_OFF="1"))
        self.assertEqual(code, 0)


class FailClosedGateTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()

    def tearDown(self):
        self.r.cleanup()

    def test_result_hook_blocks_when_the_gate_crashes(self):
        # A file where the gate's state directory belongs makes the gate raise inside the hook.
        self.r.append("pkg/calc/calc.go", "\nfunc Neg(n int) int { return -n }\n")
        self.r.write(".agent/gate", "not a directory\n")
        payload = json.dumps({"tool_input": {"worktree": self.r.dir}})
        code, _, err = sh([sys.executable, GATE, "hook", "result"], self.r.dir, stdin=payload)
        self.assertEqual(code, 2, err)
        self.assertIn("blocking the result", err)
        code, _, _ = sh([sys.executable, GATE, "hook", "result"], self.r.dir, stdin=payload,
                        env=dict(ENV, AGENT_HOOKS_OFF="1"))
        self.assertEqual(code, 0)

    def test_mutate_is_inconclusive_when_gremlins_fails_everywhere(self):
        fake = tempfile.mkdtemp()
        with open(os.path.join(fake, "gremlins"), "w") as f:
            f.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(fake, "gremlins"), 0o755)
        self.r.append("pkg/calc/calc.go", "\nfunc Neg(n int) int { return -n }\n")
        code, out, _ = sh([sys.executable, GATE, "-C", self.r.dir, "mutate"], self.r.dir,
                          env=dict(ENV, PATH=fake + os.pathsep + ENV.get("PATH", "")))
        shutil.rmtree(fake, ignore_errors=True)
        self.assertEqual(code, 3, out)
        self.assertIn("INCONCLUSIVE", out)


def _slurp(path):
    with open(path) as f:
        return f.read()


GINKGO_SUITE = """package calc

import (
	"testing"

	. "github.com/onsi/ginkgo/v2"
	. "github.com/onsi/gomega"
)

func TestCalc(t *testing.T) {
	RegisterFailHandler(Fail)
	RunSpecs(t, "calc")
}

var _ = Describe("Add", func() {
	It("adds", func() { Expect(Add(1, 2)).To(Equal(3)) })
})
"""


# Pinned so the fixture resolves offline from the module cache once these versions have been downloaded.
GINKGO_GOMOD = 'module example.com/fx\n\ngo 1.26.7\n\nrequire (\n\tgithub.com/onsi/ginkgo/v2 v2.41.0\n\tgithub.com/onsi/gomega v1.47.6\n)\n\nrequire (\n\tgithub.com/Masterminds/semver/v3 v3.5.0 // indirect\n\tgithub.com/go-logr/logr v1.4.4 // indirect\n\tgithub.com/go-task/slim-sprig/v3 v3.0.0 // indirect\n\tgithub.com/google/go-cmp v0.7.0 // indirect\n\tgithub.com/google/pprof v0.0.0-20261226191747-6a9d7e0fa8d5 // indirect\n\tgo.yaml.in/yaml/v3 v3.0.6 // indirect\n\tgolang.org/x/mod v0.44.0 // indirect\n\tgolang.org/x/net v0.65.0 // indirect\n\tgolang.org/x/sync v0.25.0 // indirect\n\tgolang.org/x/sys v0.51.0 // indirect\n\tgolang.org/x/text v0.45.0 // indirect\n\tgolang.org/x/tools v0.54.0 // indirect\n)\n'


@slow
class GinkgoValueTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        os.remove(self.r.path("pkg/calc/calc_test.go"))
        self.r.write("go.mod", GINKGO_GOMOD)
        self.r.write("pkg/calc/suite_test.go", GINKGO_SUITE)
        code, out, err = sh(["go", "mod", "tidy"], self.r.dir, env=dict(ENV, GOPROXY="off", GOFLAGS="-mod=mod"))
        if code != 0:
            self.r.cleanup()
            self.skipTest("ginkgo/gomega not in the local module cache: %s" % (out + err).strip()[-160:])
        sh(["git", "add", "-A"], self.r.dir)
        sh(["git", "commit", "-qm", "ginkgo"], self.r.dir)

    def tearDown(self):
        self.r.cleanup()

    def add_spec(self, body):
        text = _slurp(self.r.path("pkg/calc/suite_test.go"))
        self.r.write("pkg/calc/suite_test.go", text.rstrip()[:-2] + "\t" + body + "\n})\n")

    def value(self):
        with open(self.r.path(".agent/gate/test-value.json")) as f:
            return next(e for e in json.load(f) if e.get("specs"))

    def test_new_spec_that_passes_on_base_is_low_value(self):
        self.add_spec('It("adds again", func() { Expect(Add(2, 2)).To(Equal(4)) })')
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.value()["base"], "passes on base")

    def test_new_spec_that_fails_on_base_counts(self):
        self.r.append("pkg/calc/calc.go", "\nfunc Sub(a, b int) int { return a - b }\n")
        self.add_spec('It("subtracts", func() { Expect(Sub(3, 1)).To(Equal(2)) })')
        code, out, _ = self.r.gate("full")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.value()["base"], "fails on base (build)")

    def test_package_already_failing_on_base_is_inconclusive(self):
        text = _slurp(self.r.path("pkg/calc/suite_test.go"))
        self.r.commit("pkg/calc/suite_test.go", text.replace("Equal(3)", "Equal(4)"))
        self.r.write("pkg/calc/calc.go", CALC.replace("a + b", "a + b + 1"))  # head passes, base fails
        self.add_spec('It("adds one more", func() { Expect(Add(0, 0)).To(Equal(1)) })')
        self.r.gate("full")
        self.assertEqual(self.value()["base"], "inconclusive")


class VerifyClaimsTest(unittest.TestCase):
    def test_statuses(self):
        import functools
        import http.server
        import threading
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "page.html"), "w") as f:
            f.write("<html><script>var x='hidden quote';</script><p>Hooks run with exit code&nbsp;2 "
                    "to <b>block</b> the \u2019tool\u2019 call.</p><p>Write to fp (a <code>.write()</code>-supporting "
                    "<a href='#'>object</a>).</p></html>")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = "http://127.0.0.1:%d" % srv.server_address[1]
        claims = [
            {"id": "a", "url": base + "/page.html", "quote": "exit code 2 to block the 'tool' call", "date": "2026-12-01"},
            {"id": "b", "url": base + "/page.html", "quote": "something else entirely", "date": "2025-01-01"},
            {"id": "c", "url": base + "/missing.html", "quote": "x"},
            {"id": "d", "url": base + "/page.html", "quote": "hidden quote"},
            {"id": "e", "url": base + "/page.html", "quote": ""},
            {"id": "f", "url": base + "/page.html", "quote": "to fp (a .write()-supporting object)."},
        ]
        code, out, _ = sh([sys.executable, VERIFY, "--today", "2026-12-27"], d, stdin=json.dumps(claims))
        srv.shutdown()
        shutil.rmtree(d, ignore_errors=True)
        got = {c["id"]: c for c in json.loads(out)}
        self.assertEqual(got["a"]["status"], "verified")
        self.assertFalse(got["a"]["stale"])
        self.assertEqual(got["b"]["status"], "quote_not_found")
        self.assertTrue(got["b"]["stale"])
        self.assertEqual(got["c"]["status"], "fetch_failed")
        self.assertEqual(got["d"]["status"], "quote_not_found")
        self.assertEqual(got["e"]["status"], "no_quote")
        self.assertEqual(got["f"]["status"], "verified")


if __name__ == "__main__":
    unittest.main()
