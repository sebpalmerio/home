#!/usr/bin/env python3
"""Run the tests next to this file in parallel, each in its own process.

Usage: run.py [--fast] [-j N] [MODULE[.CLASS[.TEST]] ...]

--fast leaves out the tests marked @slow.
"""
import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".agent", "gate")
TIMES = os.path.join(STATE, "test-times.json")


def slow(test):
    """Mark a test method or class that --fast leaves out."""
    test.slow = True
    return test


def test_ids(names, fast):
    """The ids of the tests in names, or of all tests, without the slow ones if fast. Raises ImportError if one can't be loaded."""
    loader, ids = unittest.TestLoader(), []

    def walk(suite):
        for t in suite:
            if isinstance(t, unittest.TestSuite):
                walk(t)
            elif not (fast and (getattr(t, "slow", False)
                                or getattr(getattr(t, t._testMethodName, None), "slow", False))):
                ids.append(t.id())
    walk(loader.loadTestsFromNames(names) if names else loader.discover(HERE, "test*.py", HERE))
    if loader.errors:
        raise ImportError("\n".join(loader.errors))
    return ids


def run_one(test):
    """(test, verdict, seconds, output); the verdict is ok, skipped or FAIL."""
    start = time.time()
    p = subprocess.run([sys.executable, "-m", "unittest", test], cwd=HERE, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    skipped = re.search(r"^OK \(skipped=1\)$", p.stdout, re.M)
    ran = re.search(r"^Ran 1 test in ", p.stdout, re.M)
    verdict = "FAIL" if p.returncode or not (ran or skipped) else "skipped" if skipped else "ok"
    return test, verdict, time.time() - start, p.stdout


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("-j", type=int, default=min(8, os.cpu_count() or 1))
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    sys.path.insert(0, HERE)
    try:
        ids = test_ids(a.names, a.fast)
    except ImportError as e:
        print("FAIL can't load the tests\n%s" % e)
        return 1
    if not ids:
        print("FAIL no tests found")
        return 1
    try:
        with open(TIMES) as f:
            times = json.load(f)
    except (OSError, ValueError):
        times = {}
    # Longest first, so a slow test doesn't start last and run alone.
    ids.sort(key=lambda t: -times.get(t, 1e9))
    counts = {"ok": 0, "skipped": 0, "FAIL": 0}
    failed, start = [], time.time()
    with concurrent.futures.ThreadPoolExecutor(a.j) as pool:
        for test, verdict, secs, out in pool.map(run_one, ids):
            counts[verdict] += 1
            times[test] = round(secs, 1)
            if verdict == "FAIL":
                failed.append(test)
                print("FAIL %s\n%s" % (test, out), flush=True)
            elif verdict == "skipped":
                print("skipped %s" % test, flush=True)
    if os.path.isdir(STATE):
        with open(TIMES, "w") as f:
            json.dump(times, f, indent=1, sort_keys=True)
    for test in failed:
        print("FAIL %s" % test)
    print("%d tests in %.0fs: %d passed, %d skipped, %d failed"
          % (len(ids), time.time() - start, counts["ok"], counts["skipped"], counts["FAIL"]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
