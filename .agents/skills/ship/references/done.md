# Done

1. Run `agent-gate -C <worktree> final --json`. The work is done only if `done` is true, which takes a full pass on
   exactly the committed files. Otherwise print `NOT DONE  <reason>` and the GATE block, and stop. Never use an earlier
   pass or a hand-off pass in its place.
2. With a spec, create the empty file `<spec dir>/.shipped` only when all of these hold: `done` is true, no review lane
   failed, the ledger has no open blocker, and the spec's stop condition is met. Otherwise say on the NEXT line what is
   still open.
3. Print this block and nothing else. Take the counts from the review ledger:

```
<the GATE block, word for word>
REVIEW  <n> verified · <n> fixed · <n> deferred (<keys>) · <last round result> · stopped
ROOT CAUSE  <one line; only for a bug fix>
EVIDENCE  <worktree>/.agent/evidence.json
NEXT  <one command for the user to run; don't run it>
```

NEXT is a `gh pr create --draft` with a one-line title and a 2-4 line body for a GitHub remote, and the equivalent code
review command for any other.
