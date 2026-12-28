# When to stop

1. Round 1 reviews the change once. Its verified findings go to the user, who picks what to fix, unless they already said
   to fix everything (`--auto`). Nits are listed and not fixed.
2. The picked findings are fixed in one pass, and the full gate runs again.
3. Round 2 reviews only what changed since round 1. It runs only if something changed.
4. If round 2 finds a blocker that a fix caused, fix exactly that and run the gate once more. No review follows.
5. Stop. There is no third round unless the user asks. Hand any other finding to the user.
