---
name: ship
description: Implementation-to-finish loop. Use when the user asks to build, change, complete, or prepare work for a PR by composing focus, implementation, productionify for Go, cdk for TypeScript AWS CDK, inquisition when design-backed, review, and finish.
---

# Ship

Take a scoped change from request to final handoff. Use this for normal feature,
refactor, cleanup, and implementation work.

## Loop

1. Load `focus`.
2. Understand the request, local rules, relevant design docs, and validation
   surface.
3. Implement the smallest coherent change that satisfies the request.
4. If tests fail or behavior is unclear, switch to `repair`.
5. If Go code changed, load `productionify` and run it on touched packages.
6. If TypeScript AWS CDK code changed, load `cdk` and run it on touched stacks,
   constructs, and CDK configuration.
7. Load `security` only when the prompt explicitly requests a security review,
   security scan, secrets scan, auth/config audit, or equivalent.
8. Load `inquisition` only when design-backed behavior changed, architecture
   changed, the prompt asks for design conformance, or touched files map to an
   active design document.
9. Load `review` and address required findings.
10. Load `finish`.

## Repeat Rules

- If `productionify` changes code, rerun targeted validation.
- If `cdk` changes infrastructure code, rerun targeted CDK validation.
- If explicitly requested `security` finds a leak, unsafe auth behavior, or
  risky install path, address the highest severity coherent cluster and rerun
  the scan.
- If `inquisition` finds absence, heresy, schism, or excess, fix the highest
  severity coherent cluster and rerun the relevant part of the loop.
- If `review` finds required issues, address them before `finish`.
- If `finish` fails, return to the first failed stage.

## Handoff

End with what changed, validation run, unresolved blockers or risks, and the
`finish` verdict. Do not skip lower-level skills when their trigger conditions
are met.
