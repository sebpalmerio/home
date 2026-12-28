# Lens: go

Apply the opinionated passes in `~/.agents/skills/productionify/SKILL.md` to the changed code only: boundaries
and APIs, names and shape, types and state, control flow and errors, context and concurrency, Kubernetes
semantics, logging, tests. Report only what is a defect or a clear violation of those passes, with file and line;
not general cleanup of untouched code.
