# Diagram Spec

Every diagram starts as one YAML spec. `scripts/draw.py` turns it into a `.drawio` source and a PNG. The spec is the source of truth; never hand-edit the generated `.drawio` and then lose the spec.

## Fields

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Kebab-case file stem. Output files are `<id>.drawio`, `<id>.png`, `<id>.preview.png`. |
| `kind` | yes | `architecture`, `flow`, `option`, `k8s-topology`, `sequence`, or `state`. |
| `question` | yes | The one question the diagram answers for the reader. Not rendered. |
| `alt` | yes | Alt text: one or two sentences naming the main boxes and the direction of flow. |
| `caption` | no | One sentence placed under the image by the doc. Not rendered in the image. |
| `direction` | no | `LR` (default) or `TB`. |
| `base` | no | Path to another spec. Nodes and groups with the same `id` keep the base positions (zoom-ins and options). |
| `groups` | no | Boundaries. See Group Types. |
| `nodes` | yes* | Boxes. See Node Icons. Not used by `k8s-topology`, `sequence`, or `state`. |
| `edges` | no | Arrows. See Edges. |
| `legend` | no | `auto` (default): add a line-style legend only when both solid and dashed edges appear. `none`: never. |
| `manifests` | k8s-topology | List of manifest or Helm-rendered YAML paths, relative to the spec. |
| `mermaid` | sequence, state | Mermaid source text. |

## Group Types

| `type` | Look |
|---|---|
| `account` | Yellow box (solid `#D6B656` outline 1.5px, `#FFF2CC` fill), bold dark title inside the top-left corner. Use for every account or team ownership boundary. |
| `aws-account` | AWS4 account group. Only when the doc is AWS-reference style. |
| `region` | AWS4 region group (teal dashed, flag icon). |
| `vpc`, `subnet` | AWS4 VPC and subnet groups. |
| `eks-cluster` | Thin orange rectangle with a small EKS icon at the top-left and the cluster name next to it. |
| `namespace` | Yellow rounded box (1px outline) with the namespace name at the top-left. |
| `cell` | Grey solid rectangle; `stack: N` draws N offset copies behind it to mean "N of these". |
| `generic` | Yellow box (1px outline) for any other boundary. |

Every group has `id`, `type`, `label`, and optional `parent` (another group id). Nesting deeper than four levels fails lint. An `account`, `namespace`, or `generic` group nested inside another one alternates to the deeper `#FFE699` fill so the two boundaries stay distinct; other group types do not count toward that depth.

## Node Icons

| `icon` | Meaning |
|---|---|
| `aws:<name>` | AWS4 resource icon, for example `aws:lambda`, `aws:dynamodb`, `aws:sqs`, `aws:step_functions`, `aws:eventbridge`, `aws:eks`. Use for AWS services only. |
| `k8s:<name>` | Kubernetes community icon, for example `k8s:deploy`, `k8s:pod`, `k8s:svc`, `k8s:crd`, `k8s:ns`, `k8s:node`. Use in `k8s-topology` views and wherever the Kubernetes object kind matters. |
| `box` | White rounded rectangle. Use for components the team builds (controllers, operators, agents) and in architecture views for Kubernetes workloads. Optional `sub` adds a second line, for example `sub: Deployment`. |
| `external` | White rounded rectangle with a grey border for systems owned elsewhere. |
| `actor` | UML stick figure. Humans only. |

Every node has `id`, `label`, `icon`, and optional `group`, `sub`, and `stack`.

## Edges

| Field | Meaning |
|---|---|
| `from`, `to` | Node ids. Both must exist. |
| `label` | Short verb phrase, for example `Creates lease`. |
| `step` | String step number. `"1"`, `"2"`, ... in order; `"1'"` for an alternate branch of step 1; `"0"` for the external trigger. Rendered as `1. <label>`. |
| `style` | `solid` (default) for data or calls. `dashed` for watch, detect, notify, or human actions. |
| `both` | `true` draws arrowheads on both ends. Use sparingly. |

Step numbers must be contiguous in a flow (`1, 2, 3`), and the doc text must walk the same numbers.

## Example

```yaml
id: store-architecture
kind: architecture
question: Which accounts own which components, and how does an order reach shipping?
alt: The shop account runs the web store with the cart and shipping services; the order account runs the order service, which saves orders to a table, queues invoices, and requests shipments.
direction: LR
groups:
  - {id: backend, type: account, label: Order account}
  - {id: backendk, type: eks-cluster, parent: backend, label: Order cluster}
  - {id: shop, type: account, label: Shop account}
  - {id: shopk, type: eks-cluster, parent: shop, label: Shop cluster}
nodes:
  - {id: orders, icon: box, group: backendk, label: Order service, sub: Deployment}
  - {id: table, icon: aws:dynamodb, group: backend, label: Order table}
  - {id: queue, icon: aws:sqs, group: backend, label: Invoice queue}
  - {id: web, icon: box, group: shopk, label: Web store, sub: Deployment}
  - {id: cart, icon: external, group: shopk, label: Cart service}
  - {id: shipping, icon: external, group: shopk, label: Shipping service}
edges:
  - {from: web, to: orders, step: "1", label: Places order}
  - {from: orders, to: table, step: "2", label: Saves order}
  - {from: orders, to: queue, step: "3", label: Queues invoice}
  - {from: orders, to: shipping, step: "4", label: Requests shipment}
  - {from: cart, to: web, label: Watches carts, style: dashed}
```
