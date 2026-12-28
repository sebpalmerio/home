"""Tests for run.py, the parallel test runner, on copies next to small throwaway test files."""
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GOOD = """
import unittest
class T(unittest.TestCase):
    def test_a(self): pass
    def test_b(self): pass
    @unittest.skip("later")
    def test_c(self): pass
"""
BAD = """
import unittest
class T(unittest.TestCase):
    def test_bad(self):
        print("clue")
        self.assertEqual(1, 2)
"""


class RunTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="run-tests-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        shutil.copy(os.path.join(HERE, "run.py"), self.dir)

    def run_tests(self, files, *args):
        for name, text in files.items():
            with open(os.path.join(self.dir, name), "w") as f:
                f.write(textwrap.dedent(text))
        p = subprocess.run([sys.executable, os.path.join(self.dir, "run.py")] + list(args), cwd="/",
                           stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        return p.returncode, p.stdout

    def test_verdicts(self):
        for name, files, code, wants in (
                ("all pass", {"test_good.py": GOOD}, 0, ["2 passed, 1 skipped, 0 failed", "skipped test_good.T.test_c"]),
                ("one fails", {"test_bad.py": BAD}, 1,
                 ["FAIL test_bad.T.test_bad", "clue", "1 != 2", "2 passed, 1 skipped, 1 failed"]),
                ("one can't be imported", {"test_bad.py": "import no_such_module\n"}, 1, ["no_such_module"])):
            with self.subTest(name):
                got, out = self.run_tests(files)
                self.assertEqual(got, code, out)
                for want in wants:
                    self.assertIn(want, out)

    def test_finds_what_unittest_discovers(self):
        os.mkdir(os.path.join(self.dir, "pkg"))
        self.assertIn("4 tests in", self.run_tests({"testgood.py": GOOD, "pkg/__init__.py": "", "pkg/test_bad.py": BAD})[1])

    def test_a_test_that_kills_its_process_fails(self):
        code, out = self.run_tests({"test_exit.py": BAD.replace('print("clue")', "import os; os._exit(0)")})
        self.assertEqual(code, 1, out)

    def test_fast_leaves_out_slow_tests(self):
        marked = BAD.replace("import unittest", "import unittest\nfrom run import slow")
        for name, text in (("method", marked.replace("    def", "    @slow\n    def")),
                           ("class", marked.replace("class", "@slow\nclass"))):
            with self.subTest(name):
                files = {"test_good.py": GOOD, "test_bad.py": text}
                self.assertIn("3 tests in", self.run_tests(files, "--fast")[1])
                self.assertIn("4 tests in", self.run_tests(files)[1])


if __name__ == "__main__":
    unittest.main()
