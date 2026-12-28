# Global instructions

- Implement work in a git worktree under `./.worktrees`.
- Prefer read-only and least-privilege credentials. Never delete, modify or disable protections on production
  resources without explicit direction; when unsure whether something is production, assume it is.

## Code
- Comments: one-line "what" docs on functions; "why" only where the code needs it; no narration, change history,
  task references or guarantees.
- Each new test must fail on the base commit or kill a mutant no other test kills. Prefer a new case in an
  existing table test over a new test function.
- Run only targeted tests while iterating. Before you commit, run `agent-gate -C <worktree> handoff`. Before you call
  work done, run `agent-gate -C <worktree> full` on the committed files and check that
  `agent-gate -C <worktree> final` prints `FINAL  ok`. Include the GATE block in your final message.

## Writing style
- Commit messages: one conventional-commit subject line of at most 72 characters, no body. Trailers are fine.
- PR and code-review descriptions: at most 8 lines. One sentence of what and why, 2-3 bullets of changes, one line of
  testing. No sections.
- Review comments: at most 4 sentences, lowercase except acronyms and product names. Suggest the concrete change,
  describe code in plain words and link it. Replies are one or two sentences.
- Prose: short declarative sentences. No semicolons, no "not X but Y" or "rather than" contrasts, no colon reveals.
- No signpost sentences (`the next sections walk through`) and no template phrases (`the remaining problem is to`,
  `this design accepts`, `as follows`).
- Design docs: few inline links with the rest in References, no primer sections, no file paths or line numbers, no
  trailing periods in table cells. Argue from the mechanism, never from who rejected an idea.
- Before committing or posting text, run `style-lint --kind prose|commit|pr|review [file]` on it and fix what it reports.

## Workflows
- `spec`, `ship`, `fix`, `review` and `research` are skills here; follow them as written.
