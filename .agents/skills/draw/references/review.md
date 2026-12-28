# Visual Review

Run after lint passes with no T1 findings. Lint owns geometry; reviewers own meaning and readability.

## Panel

Spawn three reviewers in parallel with the same inputs and no shared context: the `<id>.preview.png`, the spec, `references/style.md`, and the doc section the diagram belongs to (if any). Each reviewer opens the PNG with the Read tool and answers every rubric item.

## Rubric

Score each item 1 to 5 and quote what you see when the score is below 4.

1. **Question answered.** The diagram answers the spec's `question` without the doc text.
2. **Read-back.** List every box, boundary, and numbered step you can read. The list must match the spec; at most one minor misread.
3. **Ownership.** Every account or team boundary is drawn and titled, and each component sits in the right one.
4. **Flow.** Arrows read in one main direction; numbered steps are easy to follow in order; no arrow ends nowhere.
5. **Legibility.** No label sits on a line or another label; text is readable at 800px; nothing is cropped.
6. **Density.** Nothing could be removed without losing the answer; nothing is crammed.
7. **House style.** AWS icons for AWS services, white boxes for team components, yellow solid-outline boundary boxes (nested ones in the deeper shade), orange EKS clusters, no stray colors.
8. **Consistency.** Names match the doc and, for zoom-ins and options, match the base diagram.

## Voting

A finding stands when at least two reviewers give the same item a score below 4 for the same reason. Pass when the mean score is at least 4 and no item is below 3.

## Repair

Fix standing findings by editing the spec (layout direction, grouping, labels, splitting the diagram), never by hand-editing the `.drawio`. Re-render, re-lint, and review again.

## Finding Format

```text
[<rubric item>] <score>/5 "<what you see>"
Fix: <spec change>
```
