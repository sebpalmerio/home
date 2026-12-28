- You must implement work in a git worktree under ./.worktrees. Do not forget this!!

## Writing style
- Code comments: one-line "what" docs on functions, "why" only where the code needs it, no narration.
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
- A hook runs `style-lint` on commit and PR messages. Run `style-lint --kind prose|commit|pr|review [file]` yourself on
  other text.

@~/.claude/CLAUDE.local.md
