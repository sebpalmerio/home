# Write and report

1. Write `<spec_dir>/<YYYY-MM-DD>-<slug>/` in the layout of `format.md`.
2. Run `agent-gate spec check <dir>` and fix the files until it prints `SPEC  ok`.
3. Print this block and nothing else:

```
SPEC  <dir>
  <n> requirements · <n> scenarios · <n> acceptance checks
  DISAGREED  <topic>: <the two positions> → <choice>
  ATTACKED   <requirement id>: <problem> → <fix>
  STOP CONDITION  <stop condition>
NEXT  review delta.md, then /ship <dir> (starting it approves and locks the spec)
```

DISAGREED and ATTACKED take one line each, and only when there was one.
