# Context Gathering

/write gathers context before drafting a single section. Every fact it gathers carries provenance, and only facts with an acceptable status may be asserted in the doc (E1, E4, E5). A fact that cannot be confirmed never blocks drafting; it becomes an Open Questions row and is left out of the assertion (E2, E3). Only a minimal per-type hard gate (BLOCK_DRAFT) stops drafting, and only when the doc type would be meaningless without it.

Rule IDs refer to `rules.md`. Gathering runs in the Related docs, Harvest, and Interview stages, before the Intake gate and the mandatory outline lock.

## Facts File

All gathered context lives in `<work>/facts.md`, where `<work>` is the doc's local run directory. It is one table, appended to as facts are found and updated as the author answers.

| ID | Fact | Status | Source | Used in |
|---|---|---|---|---|
| F1 | The queue retries a failed job three times before dropping it. | sourced | [queue.go#L40-L58](https://github.com/example-org/example-repo/blob/REPLACE_WITH_SHA/pkg/queue/queue.go#L40-L58) | Motivation |
| C1 | Status updates must stay under the 1 MiB object limit. | sourced | `docs/limits.md:L12` at `REPLACE_WITH_SHA` | Design, Bounds |
| D1 | Cross-region replication is deferred. | sourced | [Parent HLD: Replication Model](REPLACE_WITH_LINK) | Out of Scope |
| R1 | Two internal readers parse the `reason` field. | sourced | Internal code search results, linked per reader | Readers |
| M1 | Worst-case backlog is 3,000 jobs (1,000 jobs per shard times three shards). | derived | Inputs M2 and F4 | Design |
| F5 | Retries use a per-job budget rather than a global budget. | intent | Author, interview | Design |
| U1 | A downstream team depends on the current error string. | author-asserted | Author, interview; no artifact | Open Questions |
| U2 | The legacy client honors the new header. | unconfirmed | Not found in repo or code search | Open Questions |

**ID prefixes.** IDs are stable once assigned and are what drafters cite.

- `F`: fact about an existing system, or a design intent.
- `C`: constraint or hard requirement.
- `D`: inherited decision from a related doc (A11).
- `R`: reader of a changed interface (A10).
- `M`: metric, measurement, effort figure, or any other number (N2).
- `U`: unconfirmed item. Every fact with status `author-asserted` or `unconfirmed` is filed under a `U` ID, and each `U` maps to exactly one Open Questions row.

**Status values.**

- `sourced`: carries a source in an accepted format. Assertable.
- `derived`: computed from other facts; the Source cell lists the input IDs, and each input is sourced. Assertable with its inputs shown inline (E4).
- `intent`: the author's own design choice, scope, tenet, goal, or audience. Needs no source. Assertable as proposed content.
- `author-asserted`: the author stated a fact about an existing system, another team, a customer, or a market without a citable artifact. Not assertable; goes to Open Questions with the author as Owner.
- `unconfirmed`: a load-bearing claim no gathered source supports. Not assertable; goes to Open Questions.

Only `sourced`, `derived` with all inputs sourced, and `intent` may be asserted. A drafter that needs a fact not in the table requests an addition; it never invents one.

**Accepted source formats.**

- A URL to a doc or web page.
- A VCS permalink with `#L` lines, pinned to a SHA or tag where the host supports it.
- A repo-relative `path:Lnn` (or `path:Lnn-Lmm`) at a stated SHA.
- A linked ticket ID.
- A doc title plus its link or repo path.
- A verbatim quote (three sentences at most) with the location of one of the above.

"Used in" lists the sections that cite the fact, or `Open Questions`. A fact used nowhere is dropped from the outline, not from the table.

## Sources and Permissions

Every source below is read-only and allowed without asking the author.

- Local repo files, plus `git log` and `git blame` for history and authorship.
- Internal code search, including reader inventories for changed interfaces (A10).
- GitHub repos and files, pinned to a SHA or tag in the recorded source.
- Tickets, read by ID or search.
- Internal doc and wiki pages, read only, through the tools named in `SOURCES.md` in the exemplars directory.
- Slack search. Slack results are secondary sources (A6): label them as secondary, and prefer a primary artifact for any load-bearing claim.

Never write, comment, react, create, edit, or post anywhere outside the work directory. That covers tickets, docs, wiki pages, chat, pull requests, and the related docs themselves (X8). The only files /write writes are inside `<work>` and the approved local output path.

Record a Source for every fact at the moment it is found. Never fabricate a URL, ticket ID, SHA, line number, quote, count, or figure (E5). An identifier that cannot be traced to gathered context does not enter the facts file.

## Per-Type Checklist

Tier vocabulary, used everywhere in this skill:

- **BLOCK_DRAFT:** drafting does not start. Try to re-route first (for example, an LLD with two new owning components becomes an HLD). Refuse only when no route fits. An explicit author override renders `**Status:** Draft (context incomplete: <field ids>)` and adds an Open Questions row per missing field.
- **ASK:** search first; if not found, ask the author in the Interview. If still unknown, record a `U` fact and draft without asserting it.
- **SLOT-GATE:** a safety-bearing optional slot renders only when all its fields are present. Otherwise omit the slot and add an Open Questions row per missing field.
- **LABEL:** may stay unknown. Assert only with a qualifier or named state (illustrative, provisional, Pending, Unknown, Deferred), or move it to Open Questions.

Evidence floors (E6) are never blockers. A shortfall becomes an Open Questions row.

**All types.** Doc type and positive scope are BLOCK_DRAFT. Audience, at least one out-of-scope item (or an explicit "none"), and an owner for every boundary or workstream are ASK. The nearest sibling and acronym expansions are LABEL.

### LLD

| Field | Tier |
|---|---|
| Bounded subject (component, interface, or contract) plus one behavior-driving element (field, rule, algorithm, or validated input) | BLOCK_DRAFT |
| Parent link, plus Depends on / Enables | ASK |
| Settled or deferred decisions, each with a link (A11) | ASK |
| Current behavior behind load-bearing claims, with a primary source | ASK |
| Residual problem, 2-4 tenets, 2-4 design decisions | ASK |
| At least two alternatives with a disqualifying mechanism | ASK |
| Each state of each behavior-driving field (A9) | ASK |
| Enforcement and violation behavior for each guarantee (A7, A8) | ASK |
| Bounds with initial value and exceed behavior (N4) | ASK |
| Reader inventory and customer exposure when an existing interface changes (A10) | ASK |
| Worked-example values (A5) | LABEL |

Evidence floor: a contract LLD that changes an existing signal carries incident or ticket evidence.

### HLD

| Field | Tier |
|---|---|
| System design: two or more owning components, or a cross-component data path | BLOCK_DRAFT |
| Prototype: the experiment question plus one case with a falsifiable pass condition | BLOCK_DRAFT |
| Prototype continuation: a linked predecessor (else re-route to a first prototype) | BLOCK_DRAFT |
| Background facts, goals, non-goals | ASK |
| Each component's responsibility and owner | ASK |
| End-to-end flow, ground-truth constraints, failure modes | ASK |
| What the prototype does not prove; Proceed / Change scope / Stop evidence | ASK |
| Recorded case results (never fabricated; else `Not run` or `Pending`) | ASK |
| Security Boundary identities and permissions | SLOT-GATE |
| Validation Procedure appendix: target context per command, mirrored entry and exit gates, timeouts, restoration proof, no-secrets confirmation (F11, O5) | SLOT-GATE |
| Companion docs (child LLDs, Decision, Product) | LABEL |

Evidence floor: every Ground Truth constraint is sourced.

### Decision

| Field | Tier |
|---|---|
| Two or more options, each with a mechanism (who acts, what changes) | BLOCK_DRAFT |
| Verdict with because-reasons, or `No recommendation yet; pending <evidence>` | ASK |
| A real, quantified advantage for each losing option (A3) | ASK |
| A named cost on the chosen option (A2) | ASK |
| Hard requirements any option must satisfy | ASK |
| The cheaper consumer-side or upstream alternative, listed or ruled out | ASK |
| Effort figures, when asked (sourced or derived; else `Unknown`) | ASK |
| Decider, deadline, reversibility | LABEL |

Evidence floor: each load-bearing constraint carries a ticket, a verbatim policy quote, or a code link.

### Product

| Field | Tier |
|---|---|
| The product or capability, plus the customer it is for | BLOCK_DRAFT |
| Semantics of the enabling primitive | ASK |
| Scope sentence (`<Product> does not ...`) | ASK |
| Value mechanism (cost avoided, revenue, adoption, toil removed) | ASK |
| Customer signals, market figures, competitive matrix cells | ASK |
| Use cases | ASK |
| Roadmap, only if sequencing is asked | ASK |
| Companion HLD or Decision | LABEL |

Evidence floor: at least two sourced customer signals and sourced market figures.

## Interview

The Interview asks only about ASK fields that are still empty after related docs and harvest, and about facts that are `unconfirmed`.

- Ask at most one round of up to about eight questions, batched in one message. Order them by the sections they affect.
- Each question names the section or rule it affects ("Affects: Design, A9") and, where relevant, the reviewer pressure it prevents.
- Prefer questions that ask for an artifact ("Which file or ticket shows the current retry count?") over open prompts.
- An answer that states design intent (a choice, scope, tenet, goal, or audience) becomes an `intent` fact.
- An answer about an existing system, another team, a customer, or a market becomes `sourced` only if the author names a checkable artifact. Otherwise it becomes `author-asserted`, gets a `U` ID, and renders as an Open Questions row with the author as Owner.
- Unanswered questions become `U` facts. Drafting continues; the outline lock lists every planned Open Questions row for approval.

## Related Docs

The author may name any of these, and /write reads only what the author names:

- **Parent:** the HLD, Decision, or existing system this doc takes as fixed input.
- **Depends on** and **Enables:** docs this one consumes or unblocks.
- **Predecessor:** a prior prototype or earlier design this doc continues (X5).
- **Companion:** child LLDs, a Decision, or a Product doc that shares the subject.
- **Nearest sibling:** exactly one doc whose style choices this doc follows (X1): heading case, verdict family, Terminology placement, semicolon density, cell punctuation, and number and date style.

From each doc, extract into the facts file:

- Title and status, for lineage link text (S3).
- Owned scope, so this doc does not restate or overlap it.
- Defined terms, which seed the per-doc glossary and are reused, never redefined (X3).
- Settled and deferred decisions as `D` facts, which are fixed inputs (A11).
- Output identifiers of an upstream stage, reused verbatim (X2).

Two related docs that define one term differently, or give one concept two identifiers, produce an Interview question. A related doc that cannot be read, or whose title cannot be resolved, becomes a `U` fact and an Open Questions row; it never blocks drafting. Never edit a related doc. Suggest reciprocal links in the final report only (X8).
