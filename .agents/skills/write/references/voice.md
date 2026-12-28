# Voice

The author writes in plain, present-tense indicatives with a named component as the subject, gives the reason for every choice in the same or next sentence, and marks the limits of a proposal with named states and qualifiers instead of hedges. Arguments concede real advantages before naming the cost that outweighs them, and paragraphs often end on a short principle.

This file is the shipped, project-agnostic lexicon. Rule IDs refer to `rules.md`; that file is authoritative when the two disagree.

## Prefer

**Ownership and boundary verbs:** owns, remains, preserves, retains, governs, supplies, selects, resolves, reconstructs, rejects, decides, fails closed.

**Precision adjectives:** current, exact, explicit, deterministic, authoritative, bounded, eligible, durable, intentionally, deliberately.

**Connectives:** therefore (mid-sentence), so, because, rather than, instead of, while, unlike, "X, not Y".

**Openers and frames:** "Today,", "The remaining problem is to", "The remaining decision is", "This decision determines", "This option ranks ahead of / last because", "This design accepts that cost to", "This becomes preferable only if".

**Alternative openers (imperative, S7):** Have, Adopt, Require, Encode, Publish, Reuse.

**Modals (P2, P4):** must/never for invariants; `may` for bounded permission; `would` for options and hypotheticals; `will` only for deferred work, runtime predictions, planned ownership, or a parent's committed behavior; `should` only for norms.

**Paired roles:** name both sides of a relationship with one stable pair and use it identically throughout. The only generic pair that ships is producer / consumer. Every other pair comes from the per-doc glossary.

**Status vocabulary (P3, A14, E2).** Use these, never hedges, to mark what is not settled.

- Qualifiers on the doc's own proposal content: proposed, existing, illustrative, provisional, not yet proven.
- Named states: Unknown, Inconclusive, Pending, Deferred.
- Open ranges on sourced figures: `9–13+`.
- `unconfirmed` is never a qualifier on an asserted claim. It appears only in the non-asserting pointer sentence (E2).

**Closed vocabularies.**

- Status: Draft, Review, Approved, Deferred, or compound free text.
- Results (S11): `Passed`, `Failed`, `Blocked`, `Inconclusive`, `Not run`.
- Gates (A13): **Proceed**, **Change scope**, **Stop**.
- Reversibility: **One-way door.** / **Two-way door.**
- Verdict families (S7), one per doc: `**Why It Falls Short.**`, `**Why Not Initially.**`, `Rejected.`
- Option tag (S10): `[Preferred]`, plain text at the end of the option heading.

**Fixed strings.** Emit these byte for byte.

- Proposed callout (S5): `> Everything under this section is **proposed**, unless explicitly stated otherwise.`
- Decision-list sentence (S5): `<Two|Three|Four> design decisions are made and justified below:` with the number word equal to the list length.
- Verdict labels (S7): `**Why It Falls Short.**` and `**Why Not Initially.**` (the second only for a deferred preferred option).
- Unconfirmed pointer (E2): `Whether <X> holds is unconfirmed; see [Open Questions](#open-questions).`
- No-verdict modifier (E2): `No recommendation yet; pending <evidence>`
- Prototype gate (HLD-proto, when true): ``This is not yet a `Proceed` recommendation.``
- Open Questions header (E3): `| Question | Why it matters | What would confirm it | Owner |`
- Decision ask (P5): `I want agreement on the following decisions:`

**Inclusive terms:** allowlist, denylist, primary, leader, replica.

**Clause punctuation:** period, semicolon, colon, parentheses. Semicolon density follows the nearest sibling (P15).

## Avoid

These lists match the rule text exactly. A draft containing any of them fails the cited rule.

- **Capitalized RFC 2119 keywords (P1):** MUST, SHOULD, and the rest of the family. Use lowercase must/never/only/cannot or plain indicatives.
- **Hedges (P3):** probably, perhaps, maybe, likely, possibly, potentially, arguably, hopefully, it seems, we think, we believe, we feel. `may/could/might` are allowed only for concrete system possibilities; `approximately/roughly` only on sourced figures. A hedge never covers an unconfirmed claim; the claim moves to Open Questions (E2).
- **Sentence-initial filler (P8):** Furthermore, Moreover, Additionally, In addition, Also, Note that, It is worth noting, It should be noted, Importantly, Basically, Essentially, In this section, As mentioned, In summary, In conclusion.
- **Marketing and intensifiers (P10):** seamless, robust, powerful, easy/easily, simply, revolutionary, game-changing, cutting-edge, best-in-class, world-class, leverage, very, extremely. No contractions. Product docs may use measured persuasion only when it is tied to a cited figure.
- **Meta openers (O1):** "This document...", "The purpose of...", and any "Document goal" or "Purpose" section. The first sentence of the first body section is a concrete, sourced fact.
- **LLM tells (P10, calibrated).** A term is banned only when calibration shows zero occurrences in the author's clean corpus. The em dash is the one confirmed tell: spot checks found zero in prose, and P14 bans it. No word-level tell has a confirmed zero count yet, so the candidates (ensure, crucial, comprehensive, delve, "in order to", "not only ... but also", "it's important to") are density warnings, not bans. Prefer the plainer form anyway.
- **Em dashes (P14):** none in prose, and no spaced en dash as clause punctuation. Allowed only in H1 titles and appendix labels.
- **Vague quantities (N1):** several, many, significant, and similar words when a concrete figure exists. A missing figure becomes an Open Questions row (N2).
- **Second person (P5):** never "you". Name the role from the glossary instead of "the user".
- **Questions (P9):** none in prose, headings, or bullets.
- **Placeholders (S19):** `TBD`, `TODO`, `???`.
- **Non-inclusive terms:** whitelist, blacklist, master, slave (exempt only inside upstream URLs).

## Signature Moves

A move is a voice device, not a quota. Use one only where its slot or rule calls for it. Every noun in an instance comes from the per-doc glossary and facts file, never from the examples below. Every number is sourced or labeled illustrative (N2).

### 1. Current-State Opener
- **When:** first sentence of Motivation, Background, or The Opportunity (O1, O2).
- **Template:** `Today, <component> <does X> for each <unit>.` followed by an inline source.
- **Example:** Today, the scheduler records one priority and one enqueue time for each job.

### 2. Residual-Problem Sentence
- **When:** the standalone last sentence of the opening section; it never previews the solution (O3).
- **Template:** `The remaining problem is to <verb> <object>, <verb> <object>, and <verb> <object>.`
- **Example:** The remaining problem is to choose one response per job, apply the shared rate limits, and define when the chosen response becomes durable.

### 3. Either-Way Failure
- **When:** motivating a gap where both obvious choices lose something.
- **Template:** `<Choice A> makes <bad outcome>. <Choice B> <other bad outcome>.`
- **Example:** Keeping the cached entry makes a revoked token appear valid. Clearing it forces every reader to refetch on the next request.

### 4. Inherited Deferral
- **When:** a related doc already settled or deferred a decision (A11).
- **Template:** `We [decided to defer <change>](<link>) and accept <named cost> for the time being.`
- **Example:** We [decided to defer that change](REPLACE_WITH_LINK) and accept the existing retry race for the time being.

### 5. Bold Tenet
- **When:** LLD Tenets or HLD Goals (A4, F4).
- **Template:** `- **<Property Name>.** <event> must not <lose property>.`
- **Example:** - **Restart safety.** A controller restart must not lose pending work.

### 6. Without X, Y
- **When:** giving the reason for a mechanism or ordering (A1, A12).
- **Template:** `Without <mechanism>, <named failure>.`
- **Example:** Without a fencing token, a restarted writer can overwrite a newer record.

### 7. Negative Boundary Sentence
- **When:** at least once per principal component (N7).
- **Template:** `<Component> does not <action>[, <action>, or <action>].`
- **Example:** The router does not inspect payloads, retry failed calls, or rewrite headers.

### 8. X, Not Y
- **When:** pinning the role of an artifact or signal.
- **Template:** `<X> is a <role>, not <other role>.`
- **Example:** A candidate is a recommendation, not authorization to act.

### 9. Parallel Ownership Pair
- **When:** splitting responsibility between two components; at most twice per doc (P12).
- **Template:** `<A> owns **<concern>**. <B> owns **<concern>**.`
- **Example:** The agent owns **detection**. The controller owns **action**.

### 10. Worked Example Opener
- **When:** every precedence, merge, or bound rule (A5).
- **Template:** `Suppose <setup with concrete values>. At <value>, <outcome>. At <value>, <outcome>.` Unsourced values are labeled illustrative.
- **Example:** Suppose two rules match one job (illustrative values). At `5m`, only the retry rule applies. At `20m`, both apply and the cancel rule wins.

### 11. Fail Closed and What Continues
- **When:** every named failure or invalid input (A7).
- **Template:** `An invalid <input> disables <feature> in <scope> and emits <signal>. <Unrelated functions> continue. <Component> does not fall back to <unsafe path> because <reason>.`
- **Example:** An invalid policy file disables eviction in that process and emits a startup error. Admission and scheduling continue. The controller does not fall back to forced eviction because that would bypass the checks that rejected the file.

### 12. Single-Sentence Gate
- **When:** stating a blocking invariant in a safety model or failure table (A7, A13).
- **Template:** `Any <failed or unknown> <check> blocks <mutation>.`
- **Example:** Any failed or unknown check blocks mutation.

### 13. Cost Acceptance Sentence
- **When:** the chosen design and each load-bearing decision (A2).
- **Template:** `<Mechanism> has a cost. <What it costs>. This design accepts that cost to <purpose>.`
- **Example:** The lifetime limit has a cost. Long jobs restart more often. This design accepts that cost to keep retries bounded and explainable.

### 14. Concessive Tradeoff
- **When:** a choice gives up a benefit to prevent a harm (A2).
- **Template:** `This may forgo <benefit>, but <prevents harm>.`
- **Example:** This may forgo a cheaper response, but prevents it from overriding stronger current evidence.

### 15. Imperative Alternative
- **When:** the neutral 1-4 sentence description that opens each alternative (S7).
- **Template:** `<Have|Adopt|Require|Encode|Publish|Reuse> <mechanism> ...`
- **Example:** Have each producer publish its own retry budget on the shared status object.

### 16. Concession-Then-Cost Verdict
- **When:** the verdict of each alternative or losing option (S7, A3).
- **Template:** `**Why It Falls Short.** <real advantage>, but <outweighing mechanism>.`
- **Example:** **Why It Falls Short.** This is the stronger long-term representation, but it changes a format that existing consumers already parse.

### 17. Reversal Trigger
- **When:** optional close of a verdict, or the last sentence of an LLD (S7, S8).
- **Template:** `This becomes preferable only if <observable condition>.`
- **Example:** This becomes preferable only if the record grows beyond two fields.

### 18. Recommendation With Because
- **When:** Decision Summary verdict (S9).
- **Template:** `We recommend **<X>** because <A>, <B>, and <C>.`
- **Example:** We recommend **a typed status object** because it preserves the existing interface, gives the new data an evolvable schema, and avoids committing consumers to an encoded string.

### 19. Quantified Concession
- **When:** a losing option is faster or cheaper (A3); the quantity is sourced.
- **Template:** `<Losing option> can <advantage> <quantity> earlier, but <cost>.`
- **Example:** The annotation option can ship two to three weeks earlier, but it changes a customer-facing format.

### 20. Only New API
- **When:** separating new from existing API (N3).
- **Template:** `` `<field>` is the only new <system> API. <X> and <Y> already exist. <Values> are examples. ``
- **Example:** `spec.retryBudget` is the only new API. The queue and the job fields already exist. Quantities are examples.

### 21. Illustrative Label
- **When:** any hypothetical API, name, or example payload (N3, N2).
- **Template:** `The <name, group, and example> are illustrative rather than a final <API> design.`
- **Example:** The name, API group, and example are illustrative rather than a final API design.

### 22. Scoped Validation Label
- **When:** reporting partial validation or prototype results (A14, S11).
- **Template:** `<Result> for <exact scope>.`
- **Example:** Passed for single-node validation. Multi-node behavior is `Not run`.

### 23. Principle Closer
- **When:** ending roughly 40% of argument units; 12 words or fewer (P12).
- **Template:** `<Short declarative principle>.`
- **Example:** A bound that can be exceeded is not a bound.

### 24. Admitted Gap
- **When:** Decision docs only; the single allowed first-person admission (P5).
- **Template:** `There is no (or at least I am unaware of a) <thing> that <does X>.`
- **Example:** There is no (or at least I am unaware of a) public library that implements this protocol.

### 25. Unconfirmed Pointer
- **When:** the design depends on a claim that could not be confirmed (E2).
- **Template:** `Whether <X> holds is unconfirmed; see [Open Questions](#open-questions).`
- **Example:** Whether the upstream cache honors the TTL is unconfirmed; see [Open Questions](#open-questions).

## Domain Glossary

Project terms are not shipped. Component names, API kinds, field names, acronyms, role pairs, product names, and coined terms differ per project, so no file in this skill lists them. Nouns from the examples above are placeholders and must not appear in a draft unless the project's own sources define them.

At runtime, /write builds a glossary for each doc from the related docs (parent Terminology, nearest sibling, companion docs), the project repo (README, API and type definitions, schema names), the facts file, and the author. It is shown with the outline and approved at outline lock. Each row has this form:

| Term | Meaning | Source |
|---|---|---|
| `REPLACE_WITH_TERM` | One-sentence definition with canonical spelling and capitalization. | Link, `path:Lnn` at SHA, related doc, or `intent` when this doc coins it |

Rules that consume the glossary:

- **X3:** introduce each coined term once (a glossary bullet or Term | Meaning row, plus one bolded first use in Design) and spell it identically afterward, with no synonyms. A term defined in a related doc is linked and reused, never redefined.
- **X2:** a downstream doc reuses the upstream doc's backticked output identifiers exactly.
- **X6:** expand acronyms at first use unless a linked parent defines them.
- **X7, F2:** API kinds are capitalized as objects and lowercase as concepts; fields and literals go in inline code.
- A term whose meaning or expansion has no source is not defined by guesswork. It becomes an Open Questions row (E2).
