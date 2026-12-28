# House Style

The house style comes from the author's favorite design-doc diagrams: draw.io exports with AWS icons, ownership boundaries, and short numbered flows. `scripts/draw.py` applies it; `scripts/lint_drawio.py` checks it.

## Diagram Set Per Doc

- **Overview first.** One `architecture` diagram near the top answers "what runs where, and who owns it". Target 10 to 20 nodes; lint warns above 20 and fails above 30.
- **One zoom-in per flow.** Each `flow` diagram covers one mechanism with at most 10 nodes, reuses the overview's node ids, names, and positions (`base:`), and numbers its steps.
- **One diagram per option that differs in topology.** An `option` diagram clones the base and moves only what differs, so the reader sees the change at a glance. Options with the same topology get a table, not a diagram.
- **Kubernetes topology only when objects matter.** Use `k8s-topology` (KubeDiagrams) when the reader needs the object graph of a manifest or chart. Split it rather than exceed 30 nodes.
- **Sequence or state only for real back-and-forth or lifecycles.** Use `sequence` or `state` (mermaid converted to draw.io) sparingly.
- **No diagram** when a table says it better: permissions, sizing, cost.

## Visual Language

| Element | Rule |
|---|---|
| Font | Helvetica 12 for labels, 11 for edge labels. Node labels bold. |
| AWS services | AWS4 resource icons, never recolored, label in bold under the icon. |
| Team-built components | White rounded rectangles with a dark border; an optional second line names the Kubernetes kind (`Deployment`). |
| External systems | White rounded rectangles with a grey border. |
| Humans | UML actor, humans only. |
| Accounts and team boundaries | Yellow boxes: solid `#D6B656` outline, `#FFF2CC` fill, dark bold title inside the top-left corner. A boundary nested in another one takes the deeper `#FFE699` fill (shades alternate by nesting depth). Never dashed. Every ownership boundary the design crosses is drawn. |
| EKS clusters | Thin orange rectangle with a small EKS icon at the top-left. |
| Kubernetes objects | Kubernetes community icons in `k8s-topology` views; white boxes with a kind subtitle in architecture and flow views. |
| Repeated units | `stack: N` draws offset copies to mean "N of these". |
| Arrows | Orthogonal, dark grey. Solid for data and calls; dashed for watch, detect, notify, and human actions. |
| Edge labels | Short verb phrases on a white label background so they never sit on a line. |
| Steps | `1. <label>` on the edge, contiguous numbers, `1'` for an alternate branch, `0` for an external trigger. The doc text walks the same numbers in the same order. |
| Color | Only the AWS icon colors and the boundary yellows. No status or change colors by default. |
| Legend | Only when both solid and dashed arrows appear: a two-line legend at the bottom right. |
| Title and caption | Not inside the image. The section heading and the doc's lead-in sentence name the diagram. |

## Anti-Patterns

- Default `Text` placeholders, arrows that leave the canvas without a target, and labels drawn on top of lines.
- Stick figures for systems, mixed icon sets, or recolored AWS icons.
- One diagram that tries to show every object and every flow; split into an overview and zoom-ins.
- Names in the diagram that differ from the names in the doc text.
- Screenshots of the editor (grid, handles, cropped boxes) instead of exports.
