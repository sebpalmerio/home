---
name: productionify
description: Pre-finish Go hardening pass. Use after implementation and before finish/inquisition to make changed Go code follow opinionated Go and Kubernetes-aligned best practices.
---

# Productionify Go

Run this after a Go change is implemented and before `finish`. The job is to
make the changed Go code boring, idiomatic, testable, and ready for
`inquisition` and final validation.

This is not a broad repo cleanup skill. Do not expand into infrastructure, CI
vendor tuning, frontend work, generated artifacts, or unrelated docs unless the
user explicitly asks.

## Position In The Flow

- `productionify` fixes Go quality issues before final validation.
- `inquisition` judges whether implementation is sanctioned by design.
- `finish` verifies branch state, full validation, commit, and PR state.

Do not rebase, commit, create PRs, or declare merge readiness. If a Go cleanup
requires a design decision, surface it instead of forcing the edit.

## Reference Baseline

Load local guidance first: `AGENTS.md`, `.AGENTS.md`, nested agent docs, repo Go
standards, repo Go tooling docs, and relevant design docs.

When local guidance is silent or a rule is disputed, use these references as
audit anchors. Do not browse them by default for every invocation.

- Effective Go:
  https://go.dev/doc/effective_go
- Go Code Review Comments:
  https://go.dev/wiki/CodeReviewComments
- Google Go Style Guide:
  https://google.github.io/styleguide/go/
- Google Go Best Practices:
  https://google.github.io/styleguide/go/best-practices.html
- Kubernetes coding conventions:
  https://www.kubernetes.dev/docs/guide/coding-convention/
- Kubernetes API conventions for Kubernetes-style APIs, controllers,
  reconcilers, CLIs, and clients:
  https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md
- Kubernetes contextual logging:
  https://www.kubernetes.dev/blog/2022/05/25/contextual-logging/
- Go security practices and vulnerability scanning:
  https://go.dev/doc/security/best-practices

Use `gofumpt`, `go vet`, and repo linters when they are present or documented.

Treat local rules as policy.

## Workflow

1. Establish scope.
   - Identify touched Go modules and packages from `go.work`, `go.mod`,
     `rg --files -g '*.go'`, and the diff when available.
   - If no Go code changed, say `productionify` is not applicable and stop.
   - Work the changed packages plus directly affected neighbors. Do not claim a
     full repo pass unless every relevant package was inspected.
2. Read before editing.
   - Determine package role: command wiring, API/transport, domain,
     persistence, client/adapter, worker, generated code, test harness, or
     shared library.
   - Identify tests and public callers for the scoped packages.
   - Skip generated code unless generator inputs are in scope.
3. Fix local, behavior-preserving Go issues.
   - Prefer deletion, direct code, stronger types, smaller APIs, clearer names,
     and better tests over new abstractions.
   - If code works but violates local Go standards or the rules below, fix it.
4. Validate.
   - Run targeted tests for touched packages first.
   - Then run the repo-preferred broader command when practical. Prefer
     documented make/task targets when present; otherwise use appropriate Go
     checks such as `go test ./...`, `go test -race ./...`, `go vet`,
     `staticcheck`, `golangci-lint`, `govulncheck`, or touched binary builds.
   - If broad validation is blocked, run the strongest narrow fallback and
     report omitted checks, blockers, and residual risk.

## Opinionated Passes

### Boundaries And APIs

- Packages have one responsibility and names that describe ownership.
- `cmd/` is entrypoints and wiring, not domain logic.
- Domain and API packages do not import transport, controller wiring, or
  infrastructure adapters.
- Infrastructure, HTTP, database, cloud, Kubernetes client, and filesystem
  adapters stay at the edges.
- Treat `util`, `common`, `helpers`, and similar dumping grounds as findings.
  Move touched helpers toward capability names such as `wait`, `sets`,
  `validation`, or `retry` when the change can stay scoped.
- No thin wrapper layers that add no policy, validation, compatibility, or
  ownership value.
- Export only what other packages need. Avoid stutter; package context should
  carry meaning.
- Constructors establish invariants or hide setup; do not add `NewX` just
  because a type exists.

### Names And Shape

- Names are clear at the call site.
- Short locals are fine when scope is small and meaning is obvious; use more
  descriptive names as scope, lifetime, or ambiguity grows.
- Receiver names are short, reflect the receiver type, and stay consistent. Do
  not use `this`, `self`, or `me`.
- Keep established Go and Kubernetes idioms such as `ctx`, `err`, `req`,
  `resp`, `cfg`, `obj`, `pod`, and `node` when they read naturally.
- Exported declarations have useful Go doc comments when public contract or
  non-obvious behavior requires it.
- Comments explain why, not what. Delete stale comments and commented-out code.

### Types And State

- Prefer explicit structs for domain objects, API payloads, config, and
  inter-package data.
- Avoid `any`, `interface{}`, `map[string]any`, and unstructured blobs when a
  concrete type is clearer. Allow them for Kubernetes dynamic clients,
  unstructured resources, admission payloads, serializers, and structured
  logging APIs.
- Pointer optionals are valid when absent and zero mean different things,
  especially in Kubernetes API/defaulting semantics.
- Closed sets use typed constants or enum-like types.
- Compile-time package values are `const`.
- Package-level mutable state needs explicit justification.
- Avoid reusing a variable for unrelated meanings.

### Control Flow, Errors, And Dependencies

- Prefer early returns, shallow control flow, and error handling next to the
  failing operation.
- Use `make` for slices, maps, and channels.
- Prefer concrete types until there is a present substitution or decoupling
  need.
- Consumer packages define small interfaces when they own the abstraction.
- Do not introduce interfaces only to mock.
- Dependency injection is explicit through constructors or parameters, not
  hidden globals.
- Remove unused or disproportionate dependencies, especially those replaceable
  by the standard library without meaningful loss.
- Return errors with useful operation context and preserve inspectable causes
  where callers branch on them.
- Do not both log and return the same error along one ownership path.
- No string matching on errors.
- `panic` and `recover` are narrow and deliberate; `defer` belongs near
  resource acquisition.

### Context And Concurrency

- `context.Context` is first for request-, RPC-, reconcile-, or workflow-scoped
  operations.
- Context is not stored in structs and is never nil.
- Context values are not hidden business parameters.
- Blocking operations, I/O, timers, channels, and long-running work respect
  cancellation and deadlines.
- Goroutines have visible owner, lifetime, cancellation, and shutdown behavior.
- No fire-and-forget handler or reconcile work unless ownership moves to a real
  background runtime, workqueue, controller, or manager.
- Shared mutable state is synchronized, copied, immutable, or ownership
  transferred.

### Kubernetes Semantics

Apply only when scoped code defines Kubernetes-style APIs, controllers,
reconcilers, admission handlers, CLIs, or clients:

- Reconciliation is level-based and idempotent: converge current state toward
  desired state, do not depend on observing every intermediate edge.
- `spec` is desired state. `status` is observed state. Status updates use the
  status path/subresource where applicable.
- Required, optional, nullable, and defaulted fields are deliberate. Do not
  collapse pointer optionals that encode API semantics.
- Resource versions are opaque concurrency tokens.
- Conditions use stable API vocabulary and conventional fields: `Type`,
  `Status`, `ObservedGeneration`, `LastTransitionTime`, `Reason`, `Message`.
- Finalizers, owner references, and deletion timestamps have explicit ownership
  and cleanup behavior.
- Retries tolerate already-exists, not-found, conflict, and stale-cache cases.
- Preserve Kubernetes API errors when callers need helpers such as
  `apierrors.IsNotFound` or `apierrors.IsConflict`.

### Logging And Observability

- Follow the repo logging stack. For Kubernetes-style projects, use the
  established structured/contextual klog/logr patterns.
- Shared libraries return errors instead of logging them so callers control
  output and policy.
- Logs use structured key/value fields when fields are useful.
- Runtime setup owns logger/exporter configuration; domain packages do not.
- New request or domain-boundary log fields receive redaction review.
- Do not log raw sensitive payloads by default.
- Metrics/traces belong at request boundaries, outbound calls, and important
  workflow steps, not pure computation.

### Tests

- Tests defend behavior and contracts, not implementation details.
- Prefer public APIs, concrete package contracts, real implementations, or small
  fakes.
- Unit tests are hermetic unless dependencies are explicitly controlled.
- Use table-driven tests for repeated scenarios; use named scenario tests when
  tables hide intent.
- Test errors, cancellation, boundary cases, and concurrency ownership.
- Avoid sleeps and timing guesses; use synchronization, controlled clocks, or
  polling with deadlines.
- Kubernetes async tests wait and retry with deadlines instead of assuming
  immediate state.
- OS-specific behavior must be skipped or built out on unsupported platforms.
- Delete low-value tests that only pin trivial getters, constructors with no
  behavior, or duplicated rows covered by stronger tests.

## Do Not Fix Here

Surface these instead of forcing a productionify edit:

- behavior that conflicts with design documents
- package boundaries requiring architecture decisions
- generated files whose generator inputs are not in scope
- broad public API changes without caller and design review
- validation failures outside the changed Go scope
- performance rewrites without benchmark, profile, or clear complexity evidence

## Handoff

End with:

- packages/directories reviewed
- fixes made
- issues surfaced but not fixed, with reason
- validation run
- validation skipped, blocker, and residual risk
- whether the change is ready for `finish` from a Go-quality standpoint

Do not say the branch is ready to merge. That is `finish`.

## Example Prompts

- `Use $productionify before finish.`
- `Use $productionify to make this Go change follow our best practices.`
- `Run a productionify pass over the touched Go packages.`
