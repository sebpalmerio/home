# Red

Write tests that fail because the change doesn't exist yet.

1. Run `agent-gate -C <worktree> phase red`.
2. With a spec, read its proposal.md and delta.md and write one test per acceptance entry, under the test name it gives.
   Without one, pin the observable behavior the task asks for.
3. Run the new tests and show that they fail. A compile error because the code doesn't exist yet counts.

- Each new test must fail on the base commit or kill a mutant no other test kills. Prefer a new case in an existing table
  test over a new test function.
- A change without testable behavior, such as docs or plain config, gets no tests. Say why in the summary.
- Change no code besides the tests, and don't commit.
