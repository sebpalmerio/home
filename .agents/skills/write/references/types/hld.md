# HLD (High-Level Design)

An HLD explains the shape of a system or capability that spans two or more owning components so a new reader understands it in minutes: what it is, what changes, how the pieces connect, how each flow moves through them, and who owns each piece. It stays at components, connections, and mechanism sentences; fields, states, bounds, and per-failure behavior belong to child LLDs. Choose it when the approver signs off on system shape, an ownership split, or an experiment plan; choose LLD for one bounded component or contract, Decision when the subject is a choice between two or more named options, and Product when the question is whether to build something and for whom. The audience is engineers across the owning teams, tech leads, and principal reviewers; interface detail is handed to child LLDs.

## Variants and Modifiers

| Variant or modifier | Use when | What changes |
|---|---|---|
| system-design (default) | Two or more owning components, or a new cross-component data path. | Overview, Background anchored on an existing pattern, Requirements, What Changes, Architecture, one section per flow, one H3 per component, short cross-cutting sections, Risks and Mitigations. Decisions are made inline where they arise. Detail goes to child LLDs. |
| prototype-feasibility | An experiment with no completed predecessor that ends in an investment gate. | Title `Prototype Approach: <capability> for <product>`. `## Why This Prototype` replaces Background. Case-based journey, results, and a `## Decision` gate (Proceed / Change scope / Stop). Alternatives optional. |
| prototype-continuation | A follow-on to a completed, linked prototype. | Adds `**Relationship to prior work:**`, a contract, operator experience, build shape, `## Success Criteria` against the predecessor baseline, and a gated `## What Comes Next`. Without a predecessor link, re-route to feasibility. |
| Rollout (modifier, any variant) | The author asks for sequencing, milestones, or a dependency register. | Adds `## Rollout`. Folded from the project-plan genre; never a standalone plan doc. |
| Validation Procedure (appendix, prototype only) | The experiment has a live validation or demo. | Adds `## Appendix <Letter>: Validation Procedure` under `# Reference Appendices`. Folded from the runbook genre; never available in system-design. SLOT-GATE: render only when every safety field is known. |

A request whose scope is one component with no new owning component re-routes to LLD. A standalone runbook or project plan is refused; offer the HLD modifier instead.

## Skeleton

Markers: `[R]` required, `[C: condition]` present only when the condition holds, `[O]` optional. Resolve every `[C]` and `[O]` at outline lock.

```text
# <System or Capability>: High-Level Design                        [R]
**Status:** <Draft | Review | Approved | Deferred>                 [R] first label
**Related documents:** [<parent or product doc>](<link>); child docs in reading order: [<LLD 1>](<link>), [<LLD 2>](<link>)  [R]
**Author:** <name>                                                 [O]
## Overview                                                        [R]
### Stakeholders                                                   [O]
## Background                                                      [R]
## Requirements                                                    [R]
### Out of Scope                                                   [R]
## Terminology                                                     [C: coined terms; bullets]
## What Changes                                                    [R]
## Architecture                                                    [R]
## User Experience                                                 [C: customer-visible configuration, API, or CLI]
## <Flow or Operation> Flow                                        [R, one H2 per flow or lifecycle operation]
## Components                                                      [R]
### <Component>                                                    [R, one per new or modified component]
## <Cross-cutting concern>                                         [O, one short H2 each: Security, Deployment, Metrics, Sizing, Limits]
## Risks and Mitigations                                           [R]
## Work Breakdown                                                  [O]
## Open Questions                                                  [C: >= 1 unconfirmed item]
## References                                                      [R]
# Appendix                                                         [O]
## Appendix A: <Examples | Prior Art | Rejected Options>           [O]
```

```text
# Prototype Approach: <capability> for <product>                   [R]
**Status:** <value>                                                [R] first label
**Project milestone:** <value>                                     [O]
**Codename:** <value>  **Implementation:** [<repo>](<link>)        [O]
## Why This Prototype                                              [R]
## Ownership Boundary                                              [O]
## Architecture                                                    [R]
### Component Ownership                                            [R]
## Prototype Boundary                                              [R]
## Ground Truth                                                    [O]
## Safety Model                                                    [R]
## Experiment Journey                                              [R]
## Prototype Results                                               [C: runs recorded]
### Remaining Evidence                                             [C: required evidence is pending]
## Rollout                                                         [O]
## Alternatives Considered                                         [O]
## Decision                                                        [R]
## Explicitly Out of Scope                                         [R]
## Open Questions                                                  [C: >= 1 unconfirmed item]
## References                                                      [R]
# Reference Appendices                                             [O]
## Appendix A: Validation Procedure                                [C: live validation or demo; SLOT-GATE]
```

```text
# Prototype Approach: <capability> for <product>                   [R]
**Status:** <value>                                                [R] first label
**Relationship to prior work:** Continuation of the completed [<predecessor>](<link>)  [R]
**Project milestone:** <value>  **Codename:** <value>  **Implementation:** [<repo>](<link>)  [O]
## Why This Prototype                                              [R]
## Ownership Boundary                                              [O]
## Architecture                                                    [R]
## Control Model                                                   [C: reconciling controller]
## <Resource> Contract                                             [R]
## Status and Operator Experience                                  [R]
## Security Boundary                                               [C: actors hold permissions]
## Failure and Recovery                                            [R]
## Repository Shape                                                [R]
## Implementation Standards                                        [R]
## Testing Strategy                                                [R]
## Prototype Journey                                               [R]
## Prototype Results                                               [C: runs recorded]
## Success Criteria                                                [R]
## Rollout                                                         [O]
## Alternatives Considered                                         [O]
## Explicitly Out of Scope                                         [R]
## What Comes Next                                                 [R]
## Open Questions                                                  [C: >= 1 unconfirmed item]
## References                                                      [R]
# Reference Appendices                                             [O]
## Appendix A: Validation Procedure                                [C: live validation or demo; SLOT-GATE]
```

## Slots

Length budgets are advisory (S18, S20): system-design 1,800 to 3,000 body words; prototype variants 3,000 to 7,500 words including appendices. On overrun, propose a child LLD split (X4) instead of growing the doc.

### Shared Slots (All Variants)

| Slot | Content and budget | Format and moves | Rules |
|---|---|---|---|
| Header | 2 to 6 label lines between H1 and first H2. | `**Status:**` first, lineage label next, each lineage value a markdown link. An unresolvable link title becomes an Open Questions row. | S1, S2, S3, X8 |
| Ownership Boundary | 1 to 3 paragraphs. | Triad "<A> owns <X>. <B> owns <Y>. <C> owns <Z>." at most twice per doc. One negative boundary per principal component: "<Component> does not create or own <X>, interpret <Y>, or reproduce <Z> logic." Also "<X> is a <role>, not <other role>." | N7, P12 |
| Ground Truth | One row per external constraint. | Lead-in, then `Constraint \| Consequence`. Every constraint carries an inline source or moves to Open Questions. | E1, E6, S16 |
| Failure Modes and Safety / Safety Model / Failure and Recovery | One row per situation. | `Situation \| Required behavior`. Each row names what stops, what continues, who is unaffected, and restart behavior. Gate move: "Any <failed or unknown> <check> blocks <mutation>." Name each enforcement mechanism. | A7, A8, A14 |
| Security Boundary | One row per identity. SLOT-GATE. | `Identity \| Allowed behavior`. Render only identities whose permissions are confirmed. | A8 |
| Rollout | One row per phase or milestone, plus an optional dependency register. | `Phase \| Deliverable \| Exit criteria` or `Milestone \| Exit criterion \| Owner`. Done rows add Result. The active milestone adds its caveats and "<Milestone> is complete only when <observable state>." Register: `Dependency \| Impact \| Review gate \| Owner`. Stop is a valid outcome only at investment and launch gates. | A13, P2 |
| Alternatives Considered | 2 or more H3s (optional in prototypes). | Imperative description ("Have <component> publish..."), then `**Why It Falls Short.**` or `Rejected.`, one family per doc, same sub-blocks for every alternative. Concession first when one exists; optional "This becomes preferable only if <trigger>." | S7, P13, A3 |
| Open Questions | One row per unconfirmed item; absent when there are none. | Lead-in, then `Question \| Why it matters \| What would confirm it \| Owner`. Owner defaults to the author. Never `TBD`. | E2, E3 |
| References | One bullet per cited source. | `- [<Descriptive title>](<link>)` or `- <repo path>@<SHA>#L<n>: <what it shows>`. Companion and parent docs first. | E1, F10 |
| Reference Appendices | Not counted in the body band. | Second H1 (S1 exception). Prior Art as `Prior art \| Where it landed \| Implication`; setup and config. | S1, S13 |

### System-Design Slots

The system-design variant follows the five reference HLDs: diagrams carry the structure, prose explains, and depth is pushed to child docs with a "More detail: [<doc>](<link>)." pointer.

| Slot | Content and budget | Format and moves | Rules |
|---|---|---|---|
| Header | Status, then one Related documents line. | Parent or product doc first, then child docs in reading order. Each value is a markdown link. | S2, S3, X8 |
| Overview | 1 to 3 short paragraphs. | Opener: a plain definition, "<System> is <what it is> that lets <who> <do what> without <cost>." Then why it is needed, then what the doc covers. No meta sentence ("This document..."). | O1 |
| Stakeholders | One bullet per team. | `- **<Team>:** <what they own or review>.` | F4 |
| Background | 2 to 4 paragraphs. | Teach the platform or prior system the reader needs, then anchor on an existing pattern: "<System> follows the <existing pattern> used by <existing system>, with <N> differences:" plus one bullet per difference. A concrete reference consumer is optional. | O2, X3 |
| Requirements | 3 to 6 bullets, then Out of Scope. | User-story or capability bullets ("<Role> can <capability>."). Out of Scope is 2 to 5 noun-phrase bullets, each optionally "Covered in [<doc>](<link>)." | S17 |
| Terminology | Only coined or ambiguous terms. | `- **Term:** definition.` bullets, not a table. | X3, F4 |
| What Changes | One paragraph plus two short lists. | One paragraph on the new capability, new APIs, and what it runs on. Then `New components:` and `Modified components:` bullets, one line each. | N3, N7 |
| Architecture | 1 to 3 paragraphs. | Where each component runs, which account or cluster it lives in, and what connects to what. Diagrams are deferred until `/draw` exists; write the prose so a diagram can be drawn from it, naming every box and every connection once. | F9 |
| User Experience | 1 to 3 paragraphs plus one example. | What the customer configures and sees, then one CLI or API sketch, or one example resource, in a fenced block with a language tag and `REPLACE_WITH_*` placeholders. | F6, F2 |
| Flow sections | One H2 per flow (for example Provisioning Flow, Request Flow, Reclaim Flow), 1 to 3 paragraphs each. | A lead-in sentence, then numbered steps "1. **<Actor> <verb>.** <what happens and why>." Each step names the component that acts. Options for an open choice sit here (see Inline Decisions). | N6, A1 |
| Components | One H3 per new or modified component, 1 to 3 short paragraphs each. | What it is and whether it is new or modified, the owning team, what it runs on, what it does, and one negative boundary sentence. End with "More detail: [<LLD>](<link>)." when a child doc exists. | N7, X4 |
| Inline Decisions | Where a real choice arises inside a flow or component section. | `**Option 1: <Mechanism>** [Preferred]` and `**Option 2: <Mechanism>**`, each a short mechanism paragraph followed by a `\| Pros \| Cons \|` table with one `**Label.** sentence` per cell. The preferred option names its cost. Options appear only for real forks. | S10, A2, A3, P13 |
| Cross-cutting sections | One short H2 each, 1 to 2 paragraphs or a small table. | Security links the threat model; Deployment names what ships where; Metrics lists signal names; Sizing uses `Parameter \| Value \| Rationale` marked tunable; Limits lists service limits and the capacity they allow. | N5, F7 |
| Risks and Mitigations | 3 to 6 risks. | `**<Risk>.** <what can go wrong>. <mitigation>.` run-in paragraphs. Fail-closed behavior is stated in one sentence per risk; the per-situation matrix belongs to the child LLD. | A7, A14 |
| Work Breakdown | Optional. | `Work item \| Owner \| Estimate` with a bold **Total** row. | F7 |
| Open Questions | Only unconfirmed items. | Same table as every type. | E2, E3 |
| References | Near the end. | Every source cited in the body, companion docs first. | E1, F10 |
| Appendix | Optional. | Config examples, prior art, and rejected options, introduced by one sentence each. | S13 |

### Prototype Slots

| Slot | Variant | Content and budget | Format and moves | Rules |
|---|---|---|---|---|
| Why This Prototype | both | 2 to 4 paragraphs, then a table. | Opener: the concrete situation (feasibility) or "The completed [<predecessor>](<link>) proved <scoped result>." (continuation). Then the delta, then "It does not prove <X>." Closer: `Question \| Prototype answer`; question labels end in `?`, answers are declarative fragments. Continuation rows include "What changes?", "What remains unchanged?", and "What does it not prove?". | S11, X5, A14 |
| Architecture | both | Framing sentence plus a diagram; up to about 5 diagrams per doc. | Feasibility adds `### Component Ownership` as `Component \| Responsibility`. Case IDs in diagrams match the tables. | F9, S11 |
| Prototype Boundary | feasibility | One row per area. | `Area \| Included \| Not attempted`. | S17 |
| Experiment Journey / Prototype Journey | both | One row per case. | Case IDs `<L><N> - <Name>` (for example `C1 - Cold Start`), contiguous, reused everywhere. `Case \| Action \| Pass condition`; every pass condition is observable ("<metric or state> equals <value> within <bound>"). | A13, S11, S14 |
| Prototype Results | both | One row per case; only when Status says runs are recorded. | One header per doc: `Case \| Result \| Evidence` (default) or `Case \| Result \| Actual outcome`. Result is one of `Passed`, `Failed`, `Blocked`, `Inconclusive`, `Not run`. Scope partial passes: "Passed for <scope> validation." Evidence cells carry a source; a case with no evidence is `Not run`. | A13, A14, E1, E5 |
| Remaining Evidence | feasibility | One row per missing requirement. | `Requirement \| Status`, with status "Pending; blocks <outcome>." | A13, E2 |
| Decision | feasibility | One row per outcome. | Lead-in, then `Outcome \| Required evidence` with rows `Proceed`, `Change scope`, `Stop`, each with observable evidence. When evidence is pending, state "This is not yet a `Proceed` recommendation." A blocker is a valid result at this gate. | A13, E2 |
| Control Model | continuation | Numbered sequence, then diagram. | Bold imperative step labels; closer "<Status object> is a report, not a <workflow step>." | N6 |
| `<Resource>` Contract | continuation | Field tables plus one example. | `Field \| Meaning` and `Field \| Mutability \| Meaning`; every behavior-driving field lists each value it can take. Example YAML uses `REPLACE_WITH_*` placeholders. | A9, F6, X7 |
| Status and Operator Experience | continuation | Status block plus table. | A `text` fence of sample status output, then `Condition or field \| Purpose` with enumerated reason values. | A9, F2 |
| Repository Shape, Implementation Standards, Testing Strategy | continuation | One block or table each. | `text` tree; `Concern \| Standard`; `Layer \| High-value coverage`. | F6, F7 |
| Success Criteria | continuation | 3 to 6 numbered items. | "The prototype is complete when:" then observable criteria; at least one against the predecessor baseline. | A13, X5 |
| Explicitly Out of Scope | both | One row per deferred area. | `Area \| Deferred work`. Last body H2 for feasibility. | S17, S13 |
| What Comes Next | continuation | 1 to 3 paragraphs. | Next experiment, one ownership triad, and the gate that unlocks further work. The one allowed forward-looking H2. | P2, P12, S12 |

### Validation Procedure Appendix (Prototype Only)

Render it only when all SLOT-GATE fields are known (see Context). Every step heading is an H3 under the appendix H2, numbered contiguously from 0.

| Slot | Format and moves | Rules |
|---|---|---|
| Lead-in | Who governs the run, what it proves, and what it does not touch, plus the topology; then a diagram. | F9, S16 |
| Entry gate | "Do not begin unless <state>." followed by a dedicated proof step. | O5, A13 |
| Prepare | A non-secret env file of UPPER_SNAKE variables (`REPLACE_WITH_REGION`, `REPLACE_WITH_PROFILE`, `REPLACE_WITH_CONTEXT`). No credentials, tokens, or keys. | F11, F6 |
| Run Preflight | Opens and labels each operator pane, and checks tooling and fallbacks before any mutation. | F11 |
| Step 0: Prove the Clean Baseline | Proves the entry state with the same check the exit gate uses. | O5, S14 |
| Steps 1 to N-1 | Orientation, mutation, wait, then `Confirm: <observable state>.` Commands in `bash` fences, long-form flags, one flag per line, explicit `--profile` or `--context` on every remote command, pager disabled, explicit `--timeout` on every wait. | F11, A13 |
| Step N: Prove Full Restoration | Proves that the exit state equals the entry state. | O5, A13 |
| Exit gate | "End only when <same state restored>." Step N is its proof. | O5, A13 |

## Type-Specific Severity

HLD support is thin: one exemplar per variant and one per folded genre. Apply tiers from the rulebook with these adjustments.

- **T1 stays T1.** Every universal T1 rule applies unchanged (E1 to E5, N2, A14, F6, F13, S19, S1, S14, P1, P3, P5, P8, P9, P10, P14, F1, F5, O1, S12, A2, F10, X3).
- **Safety is T1 wherever its slot renders.** A7, A8, A13, F11, and O5 (mirrored gates in the Validation Procedure) are T1 in every variant. Prototype gates (Decision, Success Criteria, pass conditions, Rollout exit criteria) fall under A13.
- **Structure is T2 or T3.** Section order (S4b), the prototype grammar (S11), the case-ID form, the results header choice, Goals and Non-goals shape, Ownership Boundary, Compatibility, and Rollout layout are T2 by default and T3 where the rulebook already lists them there. Deviations approved at outline lock are recorded in the final report, not repaired.
- **O3 and S5** apply to prototype variants as T2 and do not apply to system-design.
- **System-design overrides.** The rulebook's HLD system-design override table applies: section-level sourcing linked on the supporting words (F14), inline decisions, no Ground Truth, Decision Summary, Components table, or failure matrix, and LLD-depth rules (A5, A9, A12, N4) do not apply. Voice rules are unchanged.
- **Promotion.** Do not raise any HLD structural rule to T1 until a second clean exemplar for that variant exists.

## Context Needed Before Drafting

Hard gate (BLOCK_DRAFT). Re-route before refusing.

- **system-design:** a named system or capability with 2 or more owning components, or a new cross-component data path. A single bounded component re-routes to LLD.
- **prototype variants:** the experiment question and at least one case `<L><N> - <Name>` with an observable pass condition.
- **prototype-continuation:** also a linked, completed predecessor. Missing link re-routes to feasibility.

Ask for these if missing (ASK). Each resolves to a source, approved author intent, or an Open Questions row; none blocks drafting.

| Field | Variant | If still unknown |
|---|---|---|
| Background facts: current system, constraint, or goal with date | all | Open Background on the first sourced fact; the rest goes to Open Questions. |
| Existing pattern the design is built on, and the differences | system-design | Background states the context without an anchor; Open Questions row. |
| New and modified components, each with owning team | system-design | Component listed without owner; Open Questions row, author as Owner. |
| Stakeholders and child docs in reading order | system-design | Omit Stakeholders; header lists only the parent. |
| Goals, Non-goals, at least one out-of-scope item | all | Outline proposes them; author approves at lock. |
| Each component with responsibility and owner | all | Ownership sentence is not asserted; Open Questions row, author as Owner. |
| Flow steps per flow or lifecycle operation | system-design | Render confirmed steps only. |
| Ground-truth constraints with sources | all | Unsourced constraint moves to Open Questions. |
| Failure situations with stop, continue, unaffected, restart | prototype-* | Outline may propose a fail-closed default for approval; otherwise Open Questions. |
| Top risks with mitigations | system-design | Outline proposes them; author approves at lock. |
| Readers of changed interfaces and a customer statement | system-design | Audit-item row in Open Questions. |
| What the prototype does not prove | prototype-* | Outline proposes it from the case list. |
| Proceed / Change scope / Stop evidence | feasibility | "Pending; blocks <X>" in Remaining Evidence, plus the not-yet-Proceed sentence. |
| Success criteria against the predecessor baseline | continuation | Outline proposes criteria from the cases. |
| Recorded results with evidence | prototype-* | `Not run` or `Pending`; never fabricated. |
| Rollout milestones, exit criteria, owners, decider, dependencies | Rollout modifier | Render confirmed milestones; unknown owner or decider goes to Open Questions. |
| At least 2 alternatives with a verdict | feasibility | Draft what exists; record the gap in Open Questions. |
| Real design forks with options | system-design | Decide inline with Option blocks; no forks means no options. |
| Companion docs (child LLDs, Decision, Product) | all | Hand off to "a child LLD" without a link, plus an Open Questions row. |

SLOT-GATE fields (Security Boundary; Validation Procedure appendix): confirmed identities and permissions; environment identifiers as variables; mirrored entry and exit invariants; a timeout per wait; tooling, fallbacks, and artifact layout; preflight panes; the restoration proof step; a no-secrets confirmation. If any is missing, omit the slot, add one Open Questions row per missing field, and draft the rest.

Outline approval is always required before rendering, and no flag skips it. Style for dates, ranges, and heading case comes from the nearest sibling or stays consistent within the doc; no global default applies.

## Self-Check

- [ ] Variant matches the gate: 2+ owning components or a cross-component path (system-design), or a question plus a falsifiable case (prototype).
- [ ] Outline lock approved, with every `[C]` and `[O]` slot resolved and recorded.
- [ ] First body section is Overview (system-design) or Why This Prototype, opening on a plain definition or concrete situation, never a meta sentence.
- [ ] System-design reads as a tour: What Changes lists new and modified components, every flow has numbered steps naming the acting component, every component H3 names its owner, and no field, state enum, bound, or per-situation failure row appears.
- [ ] Prototype variants cite every load-bearing claim inline; system-design links each source once per section on the words it supports, with no `Sources:` lines or bracketed titles, and lists them all in References. Every unconfirmed item is an Open Questions row with a concrete confirmation step and an Owner.
- [ ] Prototype failure rows state what stops, what continues, who is unaffected, and restart behavior; system-design risks each state one fail-closed sentence and a mitigation.
- [ ] Every pass condition, exit criterion, Success Criterion, and Proceed / Change scope / Stop row is observable.
- [ ] Case IDs are contiguous and identical across diagram, journey, and results; results use only the closed vocabulary and no fabricated evidence.
- [ ] Each principal component has one negative boundary sentence; the ownership triad appears at most twice.
- [ ] Options use the same sub-blocks and axes; the preferred option names an accepted cost.
- [ ] Any Validation Procedure has mirrored entry and exit gates, Step 0 and Step N proofs, and `Confirm:` on every step.
- [ ] Every command block uses `bash`, long-form flags, explicit `--profile` or `--context`, a timeout on waits, and contains no secrets or real identifiers.
- [ ] No em dashes in prose, no emoji, no filler openers, no questions outside allowed cells, no banned headings, and References is the last body H2. System-design is 1,800 to 3,000 body words.
