# Lens: correctness

Does the code do what the task or spec requires, on every path?

- Match behavior to the stated requirement and each spec scenario.
- Edge cases: empty, nil, zero, boundary values, overflow, duplicates, ordering.
- Error paths: swallowed errors, wrong error returned, partial state left behind, spurious happy-path errors.
- Concurrency: races, unclear ownership, missing cancellation or context propagation, unsynchronized shared state.
- Durable or stateful systems: can interruption or retry corrupt state?
- Contract breaks: changed API behavior, defaults, wire formats or config semantics callers rely on.
