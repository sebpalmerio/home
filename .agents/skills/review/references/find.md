# Find

Each reviewer looks through its lenses and changes nothing.

- Read the evidence pack and your lens notes in `lenses/` next to this file first, then the code they point at.
- Report only what can break: wrong behavior, a missed requirement, a regression, a security hole, or a test that can't
  catch the bug it claims to. Skip style and preference. A short list is a good list.
- Every finding needs an exact file and line, and a repro: a failing test or input, or the exact code path that
  misbehaves. No repro, no finding.
- Severity: `blocker` breaks behavior, security or data. `should_fix` is a real defect with limited reach. `nit` is
  everything else.
- Don't raise anything again that the ledger marks fixed or rejected, unless the code regressed.
- Correctness comes before performance, observability, tests and simplicity when they conflict. Recommend splitting a
  change over about 1000 lines.

In round 1, review the whole change. In round 2, review only the diff in the pack: check that each fixed finding is
resolved, and report only what that diff broke or left unresolved.
