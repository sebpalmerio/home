# Reproduce

The red phase of a bug fix. Use evidence from execution, not speculation.

1. Follow the Explore step of the `debug` skill: characterize the failure with the narrowest command, loop it with
   `-race` and `-count` when it is intermittent, and form specific hypotheses.
2. Write the smallest regression test that fails because of the bug, and show it failing.
3. If you can't reproduce it, stop, write no test, and say exactly what evidence is missing.
