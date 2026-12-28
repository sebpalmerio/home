# Record

Append the round to `<worktree>/.agent/review/<review id>/ledger.json`, and create the file if it is missing:

```json
{"review_id": "", "worktree": "",
 "rounds": [{"round": 1, "head": "", "raised": 0, "verified": [], "dropped": [], "unverified": []}],
 "findings": {"B1": {"severity": "blocker", "file": "", "line": 0, "claim": "", "repro": "", "fix": "",
                     "also": [{"line": 0, "claim": "", "repro": "", "fix": ""}], "sources": [], "lenses": [],
                     "status": "open", "round": 1}}}
```

- Copy every verified finding in full under its key. Fixing it later starts from these fields.
- Keys are B1, S1 and N1 for blockers, should-fix findings and nits. Numbering goes on from the ledger, so a key never
  names two findings.
- Status is open, fixed, deferred or rejected. A verified finding starts as open. In round 2, the ones that were just
  fixed become fixed, unless the round says they aren't resolved.
- Record rejected locations under dropped with the reason. Never drop a finding that got no verdict: list it under
  unverified.

Then print this block and nothing else, with one line per verified finding:

```
REVIEW round <n>   <raised> raised · <verified> verified · <dropped> dropped (no repro) · <n> unverified
  <key> <severity, padded to 10>  <claim, under 60 characters>   repro: <short repro or file:line>
  FLAGGED  <n> findings would undo earlier fixes (not applied)
  nits: <n> (listed in the ledger, not fixed)
```

Leave out the unverified count and the FLAGGED line when they are zero.
