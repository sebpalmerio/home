# Lens: tests

Would the tests catch the bug they claim to?

- Read the gate's per-test report (`.agent/gate/test-value.json` in the tree, and the GATE block in the pack): a
  new test that passes on the base commit doesn't test the change.
- For a bug fix, a regression test must exist and fail without the fix.
- Flag weak assertions (only "no error"), sleeps and timing guesses, tests that assert implementation details
  instead of behavior, and mocks that replace the behavior under test.
- Flag missing coverage only for risky paths the change touches, not for coverage's sake.
