# LLD (Low-Level Design)

An LLD specifies one bounded component, interface, or contract to implementable precision: every field state, ordered algorithms, precedence and bound rules with worked examples, validation, fail-closed failure and restart behavior, and observability. Choose it when the approver signs off on how one component behaves; choose HLD when the subject spans two or more new owning components or a new cross-component data path, Decision when the approver picks among options, and Product when the question is whether to build at all. The audience is peer engineers, the component's maintainers, and its direct consumers. The parent design (HLD, Decision, or an existing system) is a fixed input and is never reopened (A11).

Body band: 1,200-3,000 words excluding code, tables of code, and metadata (S18). On overrun, or when a second new owning component appears, propose a split at outline lock (X4). Never grow the doc and never write the sibling.

## Variants and Modifiers

| Name | Choose when | What changes |
|---|---|---|
| component (default) | One component's behavior is being specified. | The skeleton below as written. |
| contract | The doc defines semantics another component consumes and defers wire format or transport to it. | No code blocks. Add an `Information \| Why <Consumer> needs it` table under the owning H3 (A12). Add an Out of Scope bullet that hands transport to a named sibling. Observability is usually absent. When the doc changes an existing signal, cite incident or ticket evidence, or record its absence in Open Questions (E6). |
| modifier: pipeline-stage | A downstream doc consumes this doc's output. | `#### Output` becomes required. It lists backticked identifiers that downstream docs reuse verbatim (X2). |
| modifier: deferred-preferred | The preferred long-term alternative is deferred, not rejected. | That alternative uses `**Why Not Initially.**` plus a trigger sentence. Every other alternative keeps `**Why It Falls Short.**`; there is still one verdict family per doc for rejected options (S7, P13). |

Modifiers combine with either variant. Resolve variant and modifiers before the outline; they are part of the outline lock.

## Skeleton

Every `[C]` and `[O]` slot is resolved to present or absent in the outline, and the author approves the outline before any drafting (S5). There is no skip.

```text
# <Component or Area>: <Specific Behavior or Contract>          [R] one H1, line 1
**Status:** <Draft | Review | Approved | Deferred>               [R] first metadata label
**Parent:** [<parent title>](<link or repo path>)                [C: parent design exists]
**Depends on:** [<doc>](<link>)                                  [C: dependency doc exists]
**Enables:** [<doc>](<link>)                                     [C: enabled doc exists]

## Motivation                                                    [R]
  P1 current mechanism or parent requirement (sourced)           [R]
  P2 concrete gap or hazard                                      [R]
  P3 inherited settled or deferred decisions                     [C: inherited decisions exist]
  P4 residual-problem sentence                                   [R]
### Terminology                                                  [C: 1-3 coined terms; 4+ -> own H2 after Motivation]
## Scope                                                         [R]
### Out of Scope                                                 [R]
## Tenets                                                        [R]
## Design                                                        [R]
  proposed callout                                               [R]
  diagram                                                        [O; expected when a new data path appears]
  framing paragraph                                              [R]
  counted decision sentence + numbered decisions                 [R]
### <Mechanism>                                                  [R, one or more]
#### <Rule>                                                      [O, one rule per H4]
#### Validation                                                  [C: validated config, policy, or input]
#### Readers                                                     [C: changes an existing interface]
#### Output                                                      [C: downstream consumer; R under pipeline-stage]
### Bounds                                                       [C: the design has limits]
## Observability                                                 [C: runtime state, decisions, or blocking states]
## Alternatives Considered                                       [R, two or more H3s]
### <Alternative Name>                                           [R]
## Open Questions                                                [C: at least one unconfirmed item]
## References                                                    [O]
```

Nothing follows the last alternative except Open Questions and then References (S8, S13).

## Slots

Lengths are targets from the reference exemplar; section budgets are advisory (S20). Every load-bearing claim in any slot carries an inline source (E1) or moves to Open Questions (E2).

| Slot | Purpose and required content | Budget and formats | Move (template) | Rules |
|---|---|---|---|---|
| Header | Title, status, lineage links. | 2-5 lines. Labels in one serialization. Lineage values are markdown links. | Status first, then Parent, then Depends on / Enables. | S1, S2, S3, X8 |
| Motivation P1 | Sourced current behavior or what the parent requires. | 2-4 sentences, prose. | Opener: "Today, <Component> [<does X>](<link>)." or "<Parent> requires <behavior>." Never a meta opener. | O1, O2, E1 |
| Motivation P2 | The concrete gap, failure, or hazard. | 2-4 sentences. A numeric scenario is sourced or labeled illustrative. | "When <condition>, <Component> <bad outcome>, so <consequence>." | O2, N1, N2 |
| Motivation P3 | Consume inherited decisions without reopening them. | 1-2 sentences, each decision linked. | "[<Parent> defers <change>](<link>); this design accepts <named cost> rather than reopening that decision." | A11 |
| Motivation P4 | Isolate the residual problem. | One standalone sentence. No solution preview. | Closer: "The remaining problem is to <verb> <X>, <verb> <Y>, and <verb> <Z>." or "<Actor> needs <capability>." | O3 |
| Terminology | Define each coined term once. | Up to 3 bullets as an H3; more become an H2. `- **<Term>:** <definition>.` | One sentence per term. Bold the term once more at its first Design use. | F4, X3 |
| Scope | Positive scope. | 3-6 plain bullets, imperative verbs. | "- Define <contract>." / "- Specify <behavior>." | S4a, S17 |
| Out of Scope | Scope fence. | 3-5 noun-phrase bullets, 25 words or fewer each. | "- <Excluded concern>. Covered in [<Sibling>](<link>)." | S17, X4 |
| Tenets | Testable properties that verdicts trace to. | 2-4 bullets, `- **<Name>.** <sentence>.` | "- **<Property Name>.** <Event> must not <lose property>." Reuse a sibling's tenet name for the same property. | A4 |
| Design opening | Mark the section proposed and frame the boundary. | Fixed callout, optional diagram after a framing sentence, 1-3 sentence framing. | `> Everything under this section is **proposed**, unless explicitly stated otherwise.` then "<Component> consumes <input> and adds <boundary>." | S5, F8, F9, N3 |
| Decision list | State decisions up front. | 2-4 numbered one-sentence items. Number word equals list length. | "<Two\|Three\|Four> design decisions are made and justified below:" | S5 |
| `### <Mechanism>` | Specify behavior. H3s jointly cover every decision, roughly in list order. | Prose plus numbered algorithm steps with bold imperative labels, `text` formulas, minimal code fragments marked `// New` / `// Existing fields omitted.`, followed by semantics prose. | Rule, then reason, then cost: "<Component> <does X> because <reason>. This design accepts <cost> to <benefit>." Boundary: "<Component> does not <action>." | A1, A2, A7, A8, A12, N3, N6, N7, F6 |
| Field state table | Every state of each behavior-driving field. | One `State \| Behavior` table per field: nil/0/positive, unset/false/true, empty/one/many, missing. | Unknown state renders `Unresolved; see Open Questions`, never a guessed default. | A9 |
| `#### <Rule>` | One precedence, merge, or bound rule. | One rule per H4, one worked example each. | "For example, suppose <setup with values>. At <value>, <outcome>. At <value>, <outcome>." Label unsourced values illustrative. | A5, N2 |
| `#### Validation` | Validate the input the H3 owns. | Under the owning H3. | "An invalid <input> disables <feature> for <scope> and emits <signal>. <Unrelated function> continues." State restart behavior. | A7, A8 |
| `#### Readers` | Who reads the changed interface. | Named readers with code links, a sourced count with examples, or an audit item. | "<N> readers consume `<field>` today: <links>. We cannot inventory customer dependencies on `<field>`." Gaps go to Open Questions. | A10, E1 |
| `#### Output` | Handoff contract for the downstream consumer. | Backticked identifiers, table or list. | "<Component> emits `<identifier>` for <Consumer>; downstream docs reuse these names verbatim." | X2 |
| `### Bounds` | Limits and exceed behavior. | `Bound \| Initial Value \| Rationale`. | Rationale shows arithmetic or says provisional. "Exceeding <bound> rejects <unit> as a unit; it never truncates." | N4 |
| Observability | Make runtime decisions visible. | Rationale paragraph first, then names with labels `{a,b}`, type, update timing, enumerated values. | Cardinality: "<Unbounded values> are too numerous for metric labels, so metrics report bounded states while logs carry decision details." No runtime surface: one sentence saying why none is added. | S6, N5 |
| Alternatives Considered | Rejected mechanisms with parity. | Two or more H3s. Description 1-4 sentences, then the verdict label. | Description: "Have <Producer> publish <X>." / "Adopt <Y>." / "Require <Z>." Verdict: "**Why It Falls Short.** This is <real advantage>, but <mechanism that breaks a tenet>. This becomes preferable only if <observable condition>." | S7, A3, P13 |
| Last alternative closer | End the argument. | One sentence. | Restate a tenet, name an ownership handoff, give a reversal trigger, or name an accepted tradeoff. Never a summary. | S8 |
| Open Questions | Record every unconfirmed claim, link title, owner, or number. | `Question \| Why it matters \| What would confirm it \| Owner`. Owner defaults to the author. Absent when empty. | Lead-in: "These claims could not be confirmed from the gathered sources:" Body pointer: "Whether <X> holds is unconfirmed; see [Open Questions](#open-questions)." | E2, E3 |
| References | Optional flat list. Inline citation stays primary. | `- [<Title>](<link>)`, parent and companions first. | No bare URLs. | F10 |

An Open Questions row names a concrete check, never a vague follow-up. A generic example:

```text
| Question | Why it matters | What would confirm it | Owner |
|---|---|---|---|
| Which components read `<field>` today? | The Readers H4 and the compatibility claim in <Mechanism> depend on it. | A code search for `<field>` across <repo>, pinned to a SHA. | <Author> |
| Does <Producer> retry on a rejected <request>? | The fail-closed claim in Validation depends on it. | `<path/to/retry.ext>` at a stated SHA, or the <Producer> owner. | <Author> |
```

## Type-Specific Severity

LLD support is strong (six corpus docs, one approved exemplar). Tiers follow the global rulebook: type files never promote a rule. The structural T2 rules below are the LLD's defining shape, so a deviation needs explicit author approval at outline lock and is listed in the final report.

| Tier for LLD | Rules |
|---|---|
| T2 (defining LLD shape) | S4a H2 order; S5 callout, counted sentence, and 2-4 decisions; S7 imperative description plus verdict label; S8 ending position; S17 Out of Scope; A9 field states; A11 inherited decisions; A12 mechanism justification; N4 exceed behavior; N6 numbered algorithms; X2 under pipeline-stage. |
| T1 (global, most exercised here) | A2, A7, A8, A14, E1-E5, N2, N3, F6, P14. |
| T2 | O2, O3, A1 (target 70% or more), A4, A5, A10 (stated or recorded as an Open Question), N7, P13 alternative parity, S8 closer type, S16, X1. |
| T3 | S6 and N5 (only with a runtime surface), F9, S18, S20, X4, P12. |
| Contract variant deltas (T2) | No code blocks; `Information \| Why <Consumer> needs it` table; transport-handoff Out of Scope bullet; E6 incident or ticket evidence when changing an existing signal. The contract variant inherits every LLD T1 rule. |
| Modifier deltas | pipeline-stage: X2 and `#### Output` are T2. deferred-preferred: `**Why Not Initially.**` plus trigger is T2. |

Style choices without global defaults: heading case, range style, date format, semicolon density, and table-cell punctuation follow the nearest sibling when one is named. Otherwise, record each choice at outline lock and hold it consistent within the doc (S15, P15, F12, N1).

## Context Needed Before Drafting

**Hard gate.** An LLD cannot be drafted without both:
1. **A bounded subject.** One named component, interface, or contract.
2. **A behavior-driving element.** At least one field, rule, algorithm, or validated input to specify.

Before refusing, re-route. If the subject needs two or more new owning components, a new cross-component data path, or more than 3,000 body words, propose an HLD with child LLDs at outline lock. Refuse only when no type fits.

**Ask for these if missing.** None of them blocks. Each resolves as sourced, approved as author intent, or recorded as an Open Questions row.

| Field | If still missing after the interview |
|---|---|
| Parent design link, plus depends-on and enables docs | Omit `**Parent:**`; open P1 on the current mechanism; add an Open Questions row. |
| Settled or deferred decisions, each with a link | Do not call a decision settled without a link; record the inheritance as an Open Question. |
| Current behavior with a primary source (permalink with `#L` or SHA, ticket, doc) | Do not assert it; draft Motivation from the sourced facts that remain. |
| Residual problem, 2-4 tenets, 2-4 decisions | Propose them in the outline for author approval. |
| Two or more alternatives, including the cheaper consumer-side or upstream option | Draft what exists; add "Which other approaches were considered for <decision>?" to Open Questions. |
| Every state of each new or changed field | Render `Unresolved; see Open Questions` in the state table. |
| Enforcement and violation behavior per guarantee | State it as a proposed property with enforcement open, never as a guarantee (A14). |
| Worked-example values per rule | Derive an example from the stated rule and label it illustrative. Never invent system figures. |
| Runtime surface, bounds, output identifiers, reader inventory | Render only confirmed content; the rest goes to Open Questions. Readers gaps become an audit row. |
| Nearest sibling (optional) | Record style choices at outline lock instead. |

Unconfirmed facts go to `## Open Questions` with the author as default Owner. They never block drafting and are never hedged in place (E2, E4).

## Self-Check

- [ ] The outline, including every `[C]` and `[O]` resolution and the style choices, was approved by the author before drafting.
- [ ] H2 order matches S4a, and nothing but Open Questions and References follows the last alternative.
- [ ] Motivation opens on a sourced concrete fact and ends on one residual-problem sentence with no solution preview.
- [ ] Out of Scope has 3-5 noun-phrase bullets; Tenets has 2-4 `**Name.**` bullets.
- [ ] Design opens with the exact proposed callout, and the number word matches the decision count.
- [ ] Every behavior-driving field has a complete state table; unknown states point to Open Questions.
- [ ] Every failure, invalid input, and guarantee names what stops, what continues, the enforcement mechanism, and restart behavior.
- [ ] Every load-bearing decision names a cost or non-guarantee, and every rule H4 has a worked example.
- [ ] Every alternative has an imperative description and the same verdict family; each verdict traces to a tenet.
- [ ] Every load-bearing claim and number has an inline source or an illustrative label; nothing unconfirmed is asserted.
- [ ] Open Questions exists only if non-empty and uses the four-column table with an Owner in every row.
- [ ] No em dashes, emoji, hedges, filler openers, capitalized RFC 2119 keywords, "you", or more than two "we".
