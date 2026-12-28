#!/usr/bin/env python3
"""Render a /draw diagram spec (YAML) to draw.io XML and PNG.

usage: draw.py SPEC.yaml [--out DIR] [--no-render]

The spec contract lives in references/spec.md and the house style in
references/style.md. This script:

  * validates the spec and fails with one line per problem;
  * lays out architecture, flow, and option diagrams with Graphviz
    (`dot -Tjson`) and writes a deterministic `<id>.drawio` plus the computed
    `<id>.layout.json` that `base:` specs pin to;
  * runs KubeDiagrams for `k8s-topology` and draw.io's Mermaid import for
    `sequence` and `state`;
  * exports `<id>.png` (scale 2, border 20, diagram XML embedded) and an
    800px-wide `<id>.preview.png`, and merges an entry into `diagrams.json`.

Dependencies: Python stdlib, PyYAML, Graphviz `dot`, the draw.io desktop CLI,
and (for k8s-topology only) `kube-diagrams`. Nothing here touches the network.
"""

import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape, quoteattr

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ICONS_PATH = os.path.join(HERE, "icons.json")

KINDS = ("architecture", "flow", "option", "k8s-topology", "sequence", "state")
LAYOUT_KINDS = ("architecture", "flow", "option")
GROUP_TYPES = ("account", "aws-account", "region", "vpc", "subnet", "eks-cluster",
               "namespace", "cell", "generic")
MAX_DEPTH = 4
MAX_STACK = 6

TOP_KEYS = {"id", "kind", "question", "alt", "caption", "direction", "base", "groups",
            "nodes", "edges", "legend", "manifests", "mermaid"}
GROUP_KEYS = {"id", "type", "label", "parent", "stack"}
NODE_KEYS = {"id", "label", "icon", "group", "sub", "stack"}
EDGE_KEYS = {"from", "to", "label", "step", "style", "both"}

INK = "#232F3E"        # AWS squid ink: text, borders, arrows
GREY = "#7D8998"       # AWS group grey: external systems
SUB_TEXT = "#545B64"
# Ownership boundaries (account, namespace, generic) are draw.io's standard yellow box.
# A boundary nested in another one alternates to the deeper shade so the two stay apart.
BOUNDARY_TYPES = ("account", "namespace", "generic")
BOUNDARY_FILLS = ("#FFF2CC", "#FFE699")
BOUNDARY_STROKE = "#D6B656"
FONT = "fontFamily=Helvetica;"

ICON = 48              # AWS and Kubernetes icon edge, px
LINE_H = 15            # line height of 12px Helvetica in draw.io html labels
STACK_OFF = 6          # offset between stacked copies, px
GROUP_MARGIN = 16      # Graphviz cluster margin, pt (= px)
CLUSTER_LABEL_GAP = 4  # Graphviz puts a cluster label 4pt below the cluster top

# ---------------------------------------------------------------------------
# Text metrics: Adobe Helvetica / Helvetica-Bold AFM advance widths (1/1000 em)
# for ASCII 32..126. Good enough to size boxes the way draw.io will draw them.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HELV_B = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
           556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
           975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
           333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
           611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]


def text_width(text, size=12, bold=False):
    table = _HELV_B if bold else _HELV
    total = 0
    for ch in text:
        o = ord(ch)
        total += table[o - 32] if 32 <= o <= 126 else 600
    return total * size / 1000.0


def wrap(text, max_w, size=12, bold=False):
    """Greedy word wrap; explicit newlines in the spec are kept."""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}" if cur else word
            if cur and text_width(trial, size, bold) > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        lines.append(cur)
    return lines


def html_lines(lines):
    return "<br>".join(escape(line) for line in lines)


# ---------------------------------------------------------------------------
# Spec loading and validation

class SpecError(Exception):
    def __init__(self, path, problems):
        self.path = path
        self.problems = problems
        super().__init__("\n".join(f"{path}: error: {p}" for p in problems))


_ICONS = None


def icons():
    global _ICONS
    if _ICONS is None:
        with open(ICONS_PATH, encoding="utf-8") as f:
            _ICONS = json.load(f)
    return _ICONS


def load_spec(path):
    try:
        with open(path, encoding="utf-8") as f:
            spec = yaml.safe_load(f)
    except OSError as e:
        raise SpecError(path, [f"cannot read spec: {e.strerror}"])
    except yaml.YAMLError as e:
        raise SpecError(path, [f"invalid YAML: {e}"])
    validate(spec, path)
    return normalize(spec)


def _str(v):
    return isinstance(v, str) and v.strip() != ""


def validate(spec, path):
    """Raise SpecError listing every problem found; return None when valid."""
    errs = []
    if not isinstance(spec, dict):
        raise SpecError(path, ["spec must be a YAML mapping"])
    for key in ("id", "kind", "question", "alt"):
        if not _str(spec.get(key)):
            errs.append(f"missing required field '{key}'")
    for key in sorted(set(spec) - TOP_KEYS):
        errs.append(f"unknown field '{key}'")
    sid = spec.get("id")
    if _str(sid) and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", sid):
        errs.append(f"id '{sid}' must be kebab-case (lowercase letters, digits, dashes)")
    kind = spec.get("kind")
    if _str(kind) and kind not in KINDS:
        errs.append(f"kind '{kind}' must be one of: {', '.join(KINDS)}")
    if spec.get("direction", "LR") not in ("LR", "TB"):
        errs.append(f"direction '{spec.get('direction')}' must be LR or TB")
    if spec.get("legend", "auto") not in ("auto", "none"):
        errs.append(f"legend '{spec.get('legend')}' must be auto or none")
    for key in ("caption", "base"):
        if key in spec and not _str(spec[key]):
            errs.append(f"'{key}' must be a non-empty string")

    if kind in LAYOUT_KINDS:
        _validate_graph(spec, errs)
    elif kind == "k8s-topology":
        man = spec.get("manifests")
        if not isinstance(man, list) or not man or not all(_str(m) for m in man):
            errs.append("k8s-topology needs 'manifests': a non-empty list of YAML paths")
        else:
            base_dir = os.path.dirname(os.path.abspath(path))
            for m in man:
                if not os.path.isfile(os.path.join(base_dir, m)):
                    errs.append(f"manifest '{m}' not found (paths are relative to the spec)")
        for key in ("nodes", "edges", "groups", "base"):
            if key in spec:
                errs.append(f"'{key}' is not used by k8s-topology; remove it")
    elif kind in ("sequence", "state"):
        if not _str(spec.get("mermaid")):
            errs.append(f"{kind} needs 'mermaid': the Mermaid source text")
        for key in ("nodes", "edges", "groups", "base"):
            if key in spec:
                errs.append(f"'{key}' is not used by {kind}; remove it")
    if errs:
        raise SpecError(path, errs)


def _validate_graph(spec, errs):
    groups = spec.get("groups") or []
    nodes = spec.get("nodes")
    edges = spec.get("edges") or []
    if not isinstance(groups, list):
        errs.append("'groups' must be a list")
        groups = []
    if not isinstance(nodes, list) or not nodes:
        errs.append(f"{spec.get('kind')} needs 'nodes': a non-empty list")
        nodes = []
    if not isinstance(edges, list):
        errs.append("'edges' must be a list")
        edges = []

    seen = {}
    gids = {}
    for i, g in enumerate(groups):
        where = f"groups[{i}]"
        if not isinstance(g, dict):
            errs.append(f"{where} must be a mapping")
            continue
        for key in sorted(set(g) - GROUP_KEYS):
            errs.append(f"{where}: unknown field '{key}'")
        gid = g.get("id")
        if not _str(gid):
            errs.append(f"{where}: missing 'id'")
            continue
        where = f"group '{gid}'"
        if gid in seen:
            errs.append(f"{where}: duplicate id (already used by a {seen[gid]})")
        seen[gid] = "group"
        gids[gid] = g
        if g.get("type") not in GROUP_TYPES:
            errs.append(f"{where}: type '{g.get('type')}' must be one of: {', '.join(GROUP_TYPES)}")
        if not _str(g.get("label")):
            errs.append(f"{where}: missing 'label'")
        _check_stack(g, where, errs)
    for gid, g in gids.items():
        parent = g.get("parent")
        if parent is not None and parent not in gids:
            errs.append(f"group '{gid}': unknown parent group '{parent}'")
    # depth and cycles
    for gid in gids:
        chain, cur = [], gid
        while cur is not None and cur in gids:
            if cur in chain:
                errs.append(f"group '{gid}': parent cycle {' -> '.join(chain + [cur])}")
                break
            chain.append(cur)
            cur = gids[cur].get("parent")
        else:
            if len(chain) > MAX_DEPTH:
                errs.append(f"group '{gid}': nesting depth {len(chain)} exceeds {MAX_DEPTH} "
                            f"({' > '.join(reversed(chain))})")

    names = icons()
    nids = set()
    for i, n in enumerate(nodes):
        where = f"nodes[{i}]"
        if not isinstance(n, dict):
            errs.append(f"{where} must be a mapping")
            continue
        for key in sorted(set(n) - NODE_KEYS):
            errs.append(f"{where}: unknown field '{key}'")
        nid = n.get("id")
        if not _str(nid):
            errs.append(f"{where}: missing 'id'")
            continue
        where = f"node '{nid}'"
        if nid in seen:
            errs.append(f"{where}: duplicate id (already used by a {seen[nid]})")
        seen[nid] = "node"
        nids.add(nid)
        if not _str(n.get("label")):
            errs.append(f"{where}: missing 'label'")
        icon = n.get("icon")
        if not _str(icon):
            errs.append(f"{where}: missing 'icon'")
        elif icon.startswith("aws:"):
            if icon[4:] not in names["aws4"]:
                errs.append(f"{where}: unknown AWS4 icon '{icon}' (see scripts/icons.json 'aws4')")
        elif icon.startswith("k8s:"):
            if icon[4:] not in names["kubernetes"]:
                errs.append(f"{where}: unknown Kubernetes icon '{icon}' "
                            f"(one of: {', '.join(names['kubernetes'])})")
        elif icon not in ("box", "external", "actor"):
            errs.append(f"{where}: icon '{icon}' must be aws:<name>, k8s:<name>, box, external, or actor")
        if n.get("group") is not None and n.get("group") not in gids:
            errs.append(f"{where}: unknown group '{n.get('group')}'")
        if "sub" in n and not _str(n["sub"]):
            errs.append(f"{where}: 'sub' must be a non-empty string")
        _check_stack(n, where, errs)

    for i, e in enumerate(edges):
        where = f"edges[{i}]"
        if not isinstance(e, dict):
            errs.append(f"{where} must be a mapping")
            continue
        for key in sorted(set(e) - EDGE_KEYS):
            errs.append(f"{where}: unknown field '{key}'")
        for end in ("from", "to"):
            v = e.get(end)
            if not _str(v):
                errs.append(f"{where}: missing '{end}'")
            elif v not in nids:
                hint = " (that is a group; edges connect nodes)" if v in gids else ""
                errs.append(f"{where}: '{end}' references unknown node '{v}'{hint}")
        if e.get("from") is not None and e.get("from") == e.get("to"):
            errs.append(f"{where}: self-loop on '{e.get('from')}' is not supported")
        if e.get("style", "solid") not in ("solid", "dashed"):
            errs.append(f"{where}: style '{e.get('style')}' must be solid or dashed")
        if "label" in e and not _str(e["label"]):
            errs.append(f"{where}: 'label' must be a non-empty string")
        if "step" in e and not (isinstance(e["step"], (str, int)) and str(e["step"]).strip()):
            errs.append(f"{where}: 'step' must be a string such as \"1\" or \"1'\"")
        if "both" in e and not isinstance(e["both"], bool):
            errs.append(f"{where}: 'both' must be true or false")


def _check_stack(obj, where, errs):
    if "stack" in obj:
        s = obj["stack"]
        if not isinstance(s, int) or isinstance(s, bool) or not 1 <= s <= MAX_STACK:
            errs.append(f"{where}: 'stack' must be an integer from 1 to {MAX_STACK}")


def normalize(spec):
    spec = dict(spec)
    spec.setdefault("direction", "LR")
    spec.setdefault("legend", "auto")
    if spec["kind"] in LAYOUT_KINDS:
        spec["groups"] = [dict(g) for g in spec.get("groups") or []]
        spec["nodes"] = [dict(n) for n in spec.get("nodes") or []]
        edges = []
        for e in spec.get("edges") or []:
            e = dict(e)
            if "step" in e:
                e["step"] = str(e["step"]).strip()
            e.setdefault("style", "solid")
            edges.append(e)
        spec["edges"] = edges
    return spec


# ---------------------------------------------------------------------------
# Shape geometry and styles

AWS_ICON_STYLE = (
    "sketch=0;points=[[0,0,0],[0.25,0,0],[0.5,0,0],[0.75,0,0],[1,0,0],[0,1,0],[0.25,1,0],"
    "[0.5,1,0],[0.75,1,0],[1,1,0],[0,0.25,0],[0,0.5,0],[0,0.75,0],[1,0.25,0],[1,0.5,0],"
    "[1,0.75,0]];outlineConnect=0;fontColor=#232F3E;{fill}strokeColor=#ffffff;dashed=0;"
    "verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=12;"
    "fontStyle=1;aspect=fixed;shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{name};"
    + FONT)
K8S_ICON_STYLE = (
    "aspect=fixed;sketch=0;html=1;dashed=0;whiteSpace=wrap;verticalLabelPosition=bottom;"
    "verticalAlign=top;fillColor=#2875E2;strokeColor=#ffffff;points=[[0.005,0.63,0],"
    "[0.1,0.2,0],[0.9,0.2,0],[0.5,0,0],[0.995,0.63,0],[0.72,0.99,0],[0.5,1,0],[0.28,0.99,0]];"
    "shape=mxgraph.kubernetes.icon2;kubernetesLabel=1;prIcon={name};fontColor=#232F3E;"
    "fontSize=12;fontStyle=1;" + FONT)
BOX_STYLE = ("rounded=1;arcSize=10;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor={stroke};"
             "strokeWidth=1;fontColor=#232F3E;fontSize=12;fontStyle=1;verticalAlign=middle;" + FONT)
ACTOR_STYLE = ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;"
               "outlineConnect=0;fillColor=#FFFFFF;strokeColor=#232F3E;strokeWidth=1.5;"
               "fontColor=#232F3E;fontSize=12;fontStyle=1;" + FONT)

CONTAINER = "container=1;collapsible=0;recursiveResize=0;pointerEvents=0;html=1;whiteSpace=wrap;"
AWS_GROUP = (
    "points=[[0,0],[0.25,0],[0.5,0],[0.75,0],[1,0],[1,0.25],[1,0.5],[1,0.75],[1,1],[0.75,1],"
    "[0.5,1],[0.25,1],[0,1],[0,0.75],[0,0.5],[0,0.25]];outlineConnect=0;gradientColor=none;"
    "fontSize=12;fontStyle=1;shape=mxgraph.aws4.group;verticalAlign=top;align=left;"
    "spacingLeft=30;" + CONTAINER + FONT)
GROUP_STYLE = {
    "account": ("rounded=0;dashed=0;strokeColor=" + BOUNDARY_STROKE + ";strokeWidth=1.5;"
                "fillColor={fill};fontColor=#232F3E;fontSize=12;fontStyle=1;verticalAlign=top;"
                "align=left;spacingLeft=8;spacingTop=2;" + CONTAINER + FONT),
    "aws-account": AWS_GROUP + "grIcon=mxgraph.aws4.group_account;strokeColor=#CD2264;"
                               "fillColor=none;fontColor=#CD2264;dashed=0;",
    "region": AWS_GROUP + "grIcon=mxgraph.aws4.group_region;strokeColor=#00A4A6;fillColor=none;"
                          "fontColor=#147EBA;dashed=1;",
    "vpc": AWS_GROUP + "grIcon=mxgraph.aws4.group_vpc2;strokeColor=#8C4FFF;fillColor=none;"
                       "fontColor=#AAB7B8;dashed=0;",
    "subnet": AWS_GROUP + "grIcon=mxgraph.aws4.group_security_group;grStroke=0;"
                          "strokeColor=#00A4A6;fillColor=#E6F6F7;fontColor=#147EBA;dashed=0;",
    "eks-cluster": ("rounded=0;strokeColor=#ED7100;strokeWidth=1;fillColor=none;"
                    "fontColor=#232F3E;fontSize=12;fontStyle=1;verticalAlign=top;align=left;"
                    "spacingLeft=34;spacingTop=5;" + CONTAINER + FONT),
    "namespace": ("rounded=1;arcSize=3;absoluteArcSize=0;dashed=0;strokeColor=" + BOUNDARY_STROKE + ";"
                  "strokeWidth=1;fillColor={fill};fontColor=#232F3E;fontSize=12;fontStyle=1;"
                  "verticalAlign=top;align=left;spacingLeft=8;spacingTop=2;" + CONTAINER + FONT),
    "generic": ("rounded=0;dashed=0;strokeColor=" + BOUNDARY_STROKE + ";strokeWidth=1;"
                "fillColor={fill};fontColor=#232F3E;fontSize=12;fontStyle=1;verticalAlign=top;"
                "align=left;spacingLeft=8;spacingTop=2;" + CONTAINER + FONT),
    "cell": ("rounded=0;dashed=0;strokeColor=#7D8998;fillColor=#FFFFFF;fontColor=#5A6C86;"
             "fontSize=12;fontStyle=1;verticalAlign=top;align=left;spacingLeft=8;"
             "spacingTop=2;" + CONTAINER + FONT),
}
EKS_BADGE_STYLE = AWS_ICON_STYLE.replace("{fill}", "fillColor=#ED7100;").replace(
    "{name}", "eks").replace("verticalLabelPosition=bottom;", "").replace("fontStyle=1;", "fontStyle=0;")
EDGE_STYLE = ("edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;"
              "endArrow=block;endFill=1;endSize=6;strokeColor=#232F3E;strokeWidth=1.5;"
              "fontColor=#232F3E;fontSize=11;labelBackgroundColor=#FFFFFF;" + FONT)
LEGEND_BOX_STYLE = ("rounded=0;fillColor=#FFFFFF;strokeColor=#D5DBDB;fontSize=11;legend=1;"
                    + CONTAINER + FONT)
LEGEND_LINE_STYLE = ("shape=line;html=1;strokeWidth=1.5;strokeColor=#232F3E;fillColor=none;"
                     "labelPosition=right;verticalLabelPosition=middle;align=left;"
                     "verticalAlign=middle;spacingLeft=8;fontColor=#232F3E;fontSize=11;" + FONT)

# Label band each group type reserves at its top: (band height, extra label width).
GROUP_BAND = {
    "aws-account": (30, 34), "region": (30, 34), "vpc": (30, 34), "subnet": (30, 34),
    "eks-cluster": (30, 42),   # 24px EKS badge + gap
    "account": (22, 16), "namespace": (22, 16), "generic": (22, 16), "cell": (22, 16),
}


def aws_fill(name):
    color = icons()["aws4"][name]
    if "/" in color:
        fill, grad = color.split("/")
        return f"fillColor={fill};gradientColor={grad};gradientDirection=north;"
    return f"fillColor={color};gradientColor=none;"


def node_shape(n, direction):
    """Footprint (w, h) reserved in the layout plus the draw.io cell inside it."""
    icon = n["icon"]
    stack = n.get("stack", 1)
    extra = STACK_OFF * (stack - 1)
    if icon in ("box", "external"):
        lines = wrap(n["label"], 156, 12, True)
        sub = wrap(n["sub"], 156, 11, False) if n.get("sub") else []
        tw = max([text_width(s, 12, True) for s in lines] + [text_width(s, 11) for s in sub])
        cw = max(120, int(round(tw + 28)))
        ch = max(40, 16 + LINE_H * len(lines) + 14 * len(sub))
        value = html_lines(lines)
        if sub:
            value += ('<br><span style="font-weight:normal;font-size:11px;color:%s">%s</span>'
                      % (SUB_TEXT, html_lines(sub)))
        style = BOX_STYLE.format(stroke=INK if icon == "box" else GREY)
        fw, fh, cx, cy = cw, ch, 0, 0
        below = 0
    else:
        lines = wrap(n["label"], 132, 12, True)
        tw = max(text_width(s, 12, True) for s in lines)
        if icon == "actor":
            cw, ch = 30, 56
            style = ACTOR_STYLE
        elif icon.startswith("k8s:"):
            cw, ch = ICON, 46
            style = K8S_ICON_STYLE.replace("{name}", icon[4:])
        else:
            name = icon[4:]
            cw, ch = ICON, ICON
            style = AWS_ICON_STYLE.replace("{fill}", aws_fill(name)).replace("{name}", name)
        band = 6 + LINE_H * len(lines)
        fw = max(cw, int(round(tw + 10)))
        # In LR layouts edges meet the icon's middle, so keep the icon centred in the
        # footprint; in TB the label band only needs to sit below.
        top = band if direction == "LR" else 0
        fh = ch + band + top
        cx, cy = (fw - cw) // 2, top
        value = html_lines(lines)
        below = band
    # Stack copies fan out to the top-right; reserve the same margin on every side so
    # the front shape stays centred in its footprint and edges meet it straight.
    return {"w": fw + 2 * extra, "h": fh + 2 * extra, "cell": (cx + extra, cy + extra, cw, ch),
            "value": value, "style": style, "stack": stack, "below": below}


def group_style(g, gmap):
    """Cell style of a group; boundary fills alternate with boundary nesting depth."""
    style = GROUP_STYLE[g["type"]]
    if g["type"] in BOUNDARY_TYPES:
        level = sum(1 for a in _ancestors(g.get("parent"), gmap) if gmap[a]["type"] in BOUNDARY_TYPES)
        style = style.replace("{fill}", BOUNDARY_FILLS[level % len(BOUNDARY_FILLS)])
    return style


def group_band(g):
    band, extra_w = GROUP_BAND[g["type"]]
    label_w = int(round(text_width(g["label"], 12, True) + extra_w + 4))
    return band, label_w


def edge_label(e):
    label = e.get("label", "")
    step = e.get("step")
    if step and label:
        return f"{step}. {label}"
    return step or label


# ---------------------------------------------------------------------------
# Graphviz layout

def _q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _fixed_label(w, h):
    return ('<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="0" CELLSPACING="0"><TR>'
            f'<TD FIXEDSIZE="TRUE" WIDTH="{w}" HEIGHT="{h}"></TD></TR></TABLE>>')


def to_dot(spec, shapes):
    out = ["digraph G {",
           f"  graph [rankdir={spec['direction']} newrank=true compound=true nodesep=0.4 "
           "ranksep=0.4 pad=0 margin=0 fontname=\"Helvetica\" fontsize=12];",
           '  node [shape=box fixedsize=true label="" margin=0];',
           '  edge [fontname="Helvetica" fontsize=11 arrowsize=0.6];']
    kids = {}
    for g in spec["groups"]:
        kids.setdefault(g.get("parent"), []).append(g)
    back = back_edges(spec)
    members = {}
    for n in spec["nodes"]:
        members.setdefault(n.get("group"), []).append((n["id"], shapes[n["id"]]["w"], shapes[n["id"]]["h"]))
    # Each edge label is a fixed-size node on the edge (a -> label -> b), placed in the
    # innermost group holding both ends. Graphviz then gives every label its own slot
    # in a rank, sized with the same Helvetica 11 metrics draw.io uses.
    gmap = {g["id"]: g for g in spec["groups"]}
    node_group = {n["id"]: n.get("group") for n in spec["nodes"]}
    for i, e in enumerate(spec["edges"]):
        text = edge_label(e)
        if text:
            a = _ancestors(node_group[e["from"]], gmap)
            b = set(_ancestors(node_group[e["to"]], gmap))
            common = next((g for g in a if g in b), None)
            w, h = label_size(text)
            members.setdefault(common, []).append((label_node(i), w + 2 * LABEL_PAD, h + 8))

    def emit(parent, indent):
        for g in kids.get(parent, []):
            band, label_w = group_band(g)
            margin = GROUP_MARGIN + STACK_OFF * (g.get("stack", 1) - 1)
            out.append(f"{indent}subgraph {_q('cluster_' + g['id'])} {{")
            out.append(f"{indent}  graph [margin={margin} labelloc=t labeljust=l "
                       f"label={_fixed_label(label_w, band)}];")
            emit(g["id"], indent + "  ")
            if g["id"] not in kids and g["id"] not in members:
                # Graphviz drops a cluster with no nodes, so an empty group holds space for one icon.
                out.append(f"{indent}  {_q('__empty_' + g['id'])} [width={ICON / 72:.4f} height={ICON / 72:.4f}];")
            out.append(f"{indent}}}")
        for name, w, h in members.get(parent, []):
            out.append(f"{indent}{_q(name)} [width={w / 72:.4f} height={h / 72:.4f}];")

    emit(None, "  ")
    for i, e in enumerate(spec["edges"]):
        a, b = (e["to"], e["from"]) if i in back else (e["from"], e["to"])
        if edge_label(e):
            out.append(f"  {_q(a)} -> {_q(label_node(i))} [id=\"e{i}a\" arrowhead=none];")
            out.append(f"  {_q(label_node(i))} -> {_q(b)} [id=\"e{i}b\"];")
        else:
            out.append(f"  {_q(a)} -> {_q(b)} [id=\"e{i}a\"];")
    out.append("}")
    return "\n".join(out) + "\n"


LABEL_PAD = 14  # free run of line kept on each side of an edge label


def label_node(i):
    return f"__label{i}"


def back_edges(spec):
    """Indexes of edges that would close a cycle, taking edges in spec order.

    They are laid out reversed, so the reader's first steps set the direction of
    the diagram instead of Graphviz's own cycle breaking.
    """
    adj, back = {}, set()

    def reaches(a, b):
        stack, seen = [a], set()
        while stack:
            x = stack.pop()
            if x == b:
                return True
            if x in seen:
                continue
            seen.add(x)
            stack.extend(adj.get(x, ()))
        return False
    for i, e in enumerate(spec["edges"]):
        a, b = e["from"], e["to"]
        if reaches(b, a):
            back.add(i)
            a, b = b, a
        adj.setdefault(a, []).append(b)
    return back


def run_dot(src):
    dot = shutil.which("dot")
    if not dot:
        sys.exit("draw.py: Graphviz 'dot' not found on PATH (brew install graphviz)")
    res = subprocess.run([dot, "-Tjson"], input=src.encode(), capture_output=True)
    if res.returncode != 0:
        sys.exit("draw.py: dot failed:\n" + res.stderr.decode(errors="replace"))
    return json.loads(res.stdout)


def dot_boxes(js):
    """Absolute boxes (x, y, w, h) for nodes and clusters plus, per edge in spec order,
    the label centre and the polyline Graphviz drew. y points down."""
    top = float(js["bb"].split(",")[3])
    nodes, clusters = {}, {}
    names = {}
    for o in js.get("objects", []):
        name = o["name"]
        names[o["_gvid"]] = name
        if name.startswith("cluster_") and "bb" in o:
            x1, y1, x2, y2 = map(float, o["bb"].split(","))
            clusters[name[len("cluster_"):]] = (x1, top - y2, x2 - x1, y2 - y1)
        elif "pos" in o:
            cx, cy = map(float, o["pos"].split(","))
            w, h = float(o["width"]) * 72, float(o["height"]) * 72
            nodes[name] = (cx - w / 2, top - cy - h / 2, w, h)
    polys = {}
    for e in js.get("edges", []):
        pts = []
        for tok in e.get("pos", "").split():
            if tok.startswith(("e,", "s,")):
                continue
            x, y = map(float, tok.split(","))
            pts.append((x, top - y))
        polys[e.get("id", "")] = pts
    return nodes, clusters, polys


def label_size(text):
    return (int(round(text_width(text, 11) + 10)), 16)


# ---------------------------------------------------------------------------
# Layout with optional pinning to a base spec

def _r(box):
    return [int(round(v)) for v in box]


def _whole(boxes):
    """Boxes on whole pixels, as draw.io stores them, so routes meet ports exactly."""
    return {k: tuple(_r(b)) for k, b in boxes.items()}


def _union(boxes):
    x1 = min(b[0] for b in boxes)
    y1 = min(b[1] for b in boxes)
    x2 = max(b[0] + b[2] for b in boxes)
    y2 = max(b[1] + b[3] for b in boxes)
    return (x1, y1, x2 - x1, y2 - y1)


def _overlap(a, b, gap=0):
    return (a[0] < b[0] + b[2] + gap and b[0] < a[0] + a[2] + gap and
            a[1] < b[1] + b[3] + gap and b[1] < a[1] + a[3] + gap)


def _center(b):
    return (b[0] + b[2] / 2.0, b[1] + b[3] / 2.0)


def _ancestors(gid, gmap):
    chain = []
    while gid is not None:
        chain.append(gid)
        gid = gmap[gid].get("parent")
    return chain


def spec_digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def compute_layout(spec, spec_path, out_dir, shapes=None, _seen=None):
    """Return {'nodes': {id: box}, 'groups': {id: box}} in absolute coordinates.

    Node boxes are layout footprints; group boxes are the Graphviz cluster boxes,
    which include the title band.
    """
    shapes = shapes or {n["id"]: node_shape(n, spec["direction"]) for n in spec["nodes"]}
    all_d, groups_d, polys = dot_boxes(run_dot(to_dot(spec, shapes)))
    nodes_d = {k: all_d[k] for k in shapes}
    groups_d = {g["id"]: groups_d[g["id"]] for g in spec["groups"]}
    if not spec.get("base"):
        labels = {}
        for i, e in enumerate(spec["edges"]):
            text = edge_label(e)
            if text:
                w, h = label_size(text)
                lx, ly = _center(all_d[label_node(i)])
                labels[i] = (lx - w / 2.0, ly - h / 2.0, w, h)
        poly = {i: polys.get(f"e{i}a", []) + polys.get(f"e{i}b", []) for i in range(len(spec["edges"]))}
        return {"nodes": _whole(nodes_d), "groups": _whole(groups_d), "labels": labels, "poly": poly}

    base = load_base_layout(spec, spec_path, out_dir, _seen or set())
    gmap = {g["id"]: g for g in spec["groups"]}
    pinned_n = {n["id"] for n in spec["nodes"]
                if n["id"] in base["nodes"] and base["node_group"].get(n["id"]) == n.get("group")}
    pinned_g = {g["id"] for g in spec["groups"]
                if g["id"] in base["groups"] and base["group_parent"].get(g["id"]) == g.get("parent")}

    placed = {}
    for nid in sorted(pinned_n, key=lambda i: [n["id"] for n in spec["nodes"]].index(i)):
        bx, by, bw, bh = base["nodes"][nid]
        cx, cy = bx + bw / 2.0, by + bh / 2.0
        s = shapes[nid]
        placed[nid] = (cx - s["w"] / 2.0, cy - s["h"] / 2.0, s["w"], s["h"])

    group_boxes = {gid: tuple(base["groups"][gid]) for gid in pinned_g}
    vertical = spec["direction"] == "LR"
    for n in spec["nodes"]:
        nid = n["id"]
        if nid in placed:
            continue
        anchor = _anchor(n, spec, pinned_n)
        dx = dy = 0.0
        if anchor:
            ax, ay = _center(placed[anchor])
            dx_, dy_ = _center(nodes_d[anchor])
            dx, dy = ax - dx_, ay - dy_
        x, y, w, h = nodes_d[nid]
        box = (x + dx, y + dy, w, h)
        own = set(_ancestors(n.get("group"), gmap)) if n.get("group") else set()
        obstacles = list(placed.values()) + [b for gid, b in group_boxes.items() if gid not in own]
        if anchor and any({e["from"], e["to"]} == {nid, anchor} for e in spec["edges"]):
            # Line up with the node it connects to, so the edge runs straight.
            ax, ay = _center(placed[anchor])
            aligned = (box[0], ay - h / 2.0, w, h) if vertical else (ax - w / 2.0, box[1], w, h)
            if not any(_overlap(aligned, o, 16) for o in obstacles):
                box = aligned
        placed[nid] = _free_spot(box, obstacles, vertical)

    # Groups bottom-up: pinned groups keep their base box and grow to fit; new groups
    # wrap their children.
    depth = {g["id"]: len(_ancestors(g["id"], gmap)) for g in spec["groups"]}
    for g in sorted(spec["groups"], key=lambda g: -depth[g["id"]]):
        gid = g["id"]
        child_boxes = [placed[n["id"]] for n in spec["nodes"] if n.get("group") == gid]
        child_boxes += [group_boxes[c["id"]] for c in spec["groups"] if c.get("parent") == gid]
        band, label_w = group_band(g)
        m = GROUP_MARGIN + STACK_OFF * (g.get("stack", 1) - 1)
        need = None
        if child_boxes:
            u = _union(child_boxes)
            top_pad = m + band + CLUSTER_LABEL_GAP
            need = (u[0] - m, u[1] - top_pad, max(u[2] + 2 * m, label_w + 2 * m), u[3] + m + top_pad)
        boxes = [b for b in (group_boxes.get(gid), need) if b]
        if not boxes:  # empty new group: keep the size Graphviz gave it
            boxes = [groups_d[gid]]
        group_boxes[gid] = _union(boxes)

    # Labels of edges the base also draws (same ends, same occurrence) keep the base
    # label position, so the reader sees the same arrow in the same place.
    labels = {}
    for i, key in enumerate(edge_keys(spec)):
        text = edge_label(spec["edges"][i])
        e = spec["edges"][i]
        if text and key in base["labels"] and e["from"] in pinned_n and e["to"] in pinned_n:
            cx, cy = _center(base["labels"][key])
            w, h = label_size(text)
            labels[i] = (cx - w / 2.0, cy - h / 2.0, w, h)
    return {"nodes": _whole(placed), "groups": _whole(group_boxes), "labels": labels, "poly": {}}


def edge_keys(spec):
    seen, keys = {}, []
    for e in spec["edges"]:
        k = f"{e['from']}>{e['to']}"
        seen[k] = seen.get(k, 0) + 1
        keys.append(f"{k}#{seen[k]}")
    return keys


def _anchor(n, spec, pinned):
    for e in spec["edges"]:
        if e["from"] == n["id"] and e["to"] in pinned:
            return e["to"]
        if e["to"] == n["id"] and e["from"] in pinned:
            return e["from"]
    for m in spec["nodes"]:
        if m["id"] in pinned and m.get("group") == n.get("group"):
            return m["id"]
    for m in spec["nodes"]:
        if m["id"] in pinned:
            return m["id"]
    return None


def _free_spot(box, obstacles, vertical, step=20, gap=16):
    def free(b):
        return not any(_overlap(b, o, gap) for o in obstacles)
    if free(box):
        return box
    x, y, w, h = box
    for k in range(1, 80):
        d = k * step
        moves = [(0, d), (0, -d), (d, 0), (-d, 0)] if vertical else [(d, 0), (-d, 0), (0, d), (0, -d)]
        for mx, my in moves:
            cand = (x + mx, y + my, w, h)
            if free(cand):
                return cand
    return box


def load_base_layout(spec, spec_path, out_dir, seen):
    base_path = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(spec_path)), spec["base"]))
    if base_path in seen or os.path.abspath(spec_path) == base_path:
        sys.exit(f"draw.py: base cycle through {base_path}")
    if not os.path.isfile(base_path):
        sys.exit(f"draw.py: {spec_path}: base spec '{spec['base']}' not found ({base_path})")
    base_spec = load_spec(base_path)
    if base_spec["kind"] not in LAYOUT_KINDS:
        sys.exit(f"draw.py: {spec_path}: base must be an architecture, flow, or option spec")
    if base_spec["direction"] != spec["direction"]:
        sys.exit(f"draw.py: {spec_path}: direction {spec['direction']} differs from base "
                 f"direction {base_spec['direction']}; positions would not line up")
    digest = spec_digest(base_path)
    lay_path = os.path.join(out_dir, base_spec["id"] + ".layout.json")
    data = None
    if os.path.isfile(lay_path):
        with open(lay_path, encoding="utf-8") as f:
            data = json.load(f)
        if data.get("spec_sha256") != digest:
            data = None  # base spec changed since that layout was written
    if data is None:
        base_shapes = {n["id"]: node_shape(n, base_spec["direction"]) for n in base_spec["nodes"]}
        lay = compute_layout(base_spec, base_path, out_dir, base_shapes,
                             _seen=seen | {os.path.abspath(spec_path)})
        route_edges(base_spec, lay, base_shapes)
        data = layout_json(base_spec, lay, digest)
    return {"nodes": data["nodes"], "groups": data["groups"], "labels": data.get("labels", {}),
            "node_group": data.get("node_group", {}), "group_parent": data.get("group_parent", {})}


def layout_json(spec, lay, digest):
    return {
        "id": spec["id"],
        "spec_sha256": digest,
        "direction": spec["direction"],
        "nodes": {n["id"]: _r(lay["nodes"][n["id"]]) for n in spec["nodes"]},
        "groups": {g["id"]: _r(lay["groups"][g["id"]]) for g in spec["groups"]},
        "labels": {k: _r(lay["labels"][i]) for i, k in enumerate(edge_keys(spec)) if i in lay["labels"]},
        "node_group": {n["id"]: n.get("group") for n in spec["nodes"]},
        "group_parent": {g["id"]: g.get("parent") for g in spec["groups"]},
    }


# ---------------------------------------------------------------------------
# Orthogonal edge routing
#
# Graphviz decides ranks, order, and where each edge label goes; it does not draw
# orthogonal edges with labels. So routes are built here, in a (u, v) frame where u
# runs along the ranks (x for LR, y for TB) and v across them. Each edge takes the
# cheapest of a few route shapes, scored mostly by bends:
#   * straight (0 bends) when the two boxes overlap across the line between them;
#   * an L (1 bend) that leaves one box on one side and enters the other on a side
#     at right angles to it;
#   * a Z (2 bends) with one jog, and a route with two jogs only when nothing
#     simpler fits.
# Every route leaves its source and enters its target perpendicular to the side,
# with straight end runs long enough for the arrowhead. A route never passes through
# a node, a label, or a group title; it keeps clear of group borders and of other
# edges and avoids crossing them. Ports move off the middle of a side only as far as
# that needs. The label goes on its own edge, as close to the room Graphviz left for
# it as the route allows. Edges that can run straight are routed first; then every
# edge is routed once more against all the others.
# The result is written as explicit waypoints plus exit/entry constraints, so
# draw.io draws exactly this route.

ROUTE_PAD = 8      # clearance between a line and a box it passes
PORT_INSET = 6     # ports keep this far from a box corner
MIN_END = 20       # straight run into the target that carries the arrowhead
MIN_EXIT = 12      # straight run out of the source
LINE_GAP = 10      # parallel lines closer than this read as one
BORDER_GAP = 10    # lines running along a group border keep this far from it
LABEL_END = 10     # line left visible between a label and a bend
COST = {"bend": 100, "cross": 1000, "hit": 10000, "overlap": 3000, "border": 300,
        "short_end": 2000, "end": 10, "short_exit": 500, "exit": 5, "tiny_jog": 80,
        "port": 0.1, "label": 0.2, "label_across": 8, "length": 0.02, "enter": 20, "outside": 2}
XY_SIDE = {"LR": {"u+": "right", "u-": "left", "v+": "bottom", "v-": "top"},
           "TB": {"u+": "bottom", "u-": "top", "v+": "right", "v-": "left"}}


def _uv(direction):
    if direction == "LR":
        return (lambda x, y: (x, y)), (lambda u, v: (u, v)), (lambda b: b)
    return ((lambda x, y: (y, x)), (lambda u, v: (v, u)),
            (lambda b: (b[1], b[0], b[3], b[2])))


def group_title_box(g, rect):
    band, label_w = group_band(g)
    return (rect[0], rect[1], label_w + 6, band)


def _samples(lo, hi, prefs=(), step=6):
    """Whole coordinates in [lo, hi]: a grid plus the preferred values, clamped."""
    if hi < lo - 1e-6:
        return []
    a, b = math.ceil(lo - 1e-6), math.floor(hi + 1e-6)
    if b < a:
        return [int(round((lo + hi) / 2.0))]
    out = set(range(a, b + 1, step)) | {b}
    for p in prefs:
        if p is not None:
            out.add(int(round(min(max(p, a), b))))
    return sorted(out)


def _seglen(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _seg_hits(a, b, box, pad):
    """Does the axis-parallel segment a-b come closer than pad to the inside of box?"""
    u1, u2 = sorted((a[0], b[0]))
    v1, v2 = sorted((a[1], b[1]))
    return (u1 < box[0] + box[2] + pad and u2 > box[0] - pad and
            v1 < box[1] + box[3] + pad and v2 > box[1] - pad)


def _along_u(a, b):
    return abs(a[1] - b[1]) < 0.5


def _seg_meet(a, b, c, d):
    """'cross' when perpendicular segments cross, 'overlap' when parallel ones run too close."""
    ha, hc = _along_u(a, b), _along_u(c, d)
    if ha == hc:
        k = 1 if ha else 0     # the coordinate both keep constant
        if abs(a[k] - c[k]) >= LINE_GAP:
            return None
        lo1, hi1 = sorted((a[1 - k], b[1 - k]))
        lo2, hi2 = sorted((c[1 - k], d[1 - k]))
        return "overlap" if min(hi1, hi2) - max(lo1, lo2) > 0.5 else None
    if not ha:
        a, b, c, d = c, d, a, b
    u1, u2 = sorted((a[0], b[0]))
    v1, v2 = sorted((c[1], d[1]))
    return "cross" if u1 < c[0] < u2 and v1 < a[1] < v2 else None


def route_edges(spec, lay, shapes):
    """Return one route per edge and fill lay['labels'] with every label box."""
    to_uv, to_xy, box_uv = _uv(spec["direction"])
    xy_side = XY_SIDE[spec["direction"]]
    edges = spec["edges"]
    gmap = {g["id"]: g for g in spec["groups"]}
    rects = {gid: group_rect(gmap[gid], lay["groups"][gid]) for gid in gmap}
    node_group = {n["id"]: n.get("group") for n in spec["nodes"]}

    cell_xy, foot, ink = {}, {}, {}
    for n in spec["nodes"]:
        nid, s = n["id"], shapes[n["id"]]
        fx, fy, fw, fh = lay["nodes"][nid]
        cx, cy, cw, ch = s["cell"]
        extra = STACK_OFF * (s["stack"] - 1)
        cell_xy[nid] = (fx + cx, fy + cy, cw, ch)
        foot[nid] = box_uv((fx, fy, fw, fh))
        # What a route may not cross on its own end nodes: the shapes and their text.
        ink[nid] = [box_uv((fx + cx, fy + cy - extra, cw + extra, ch + extra))]
        if s["below"]:
            ink[nid].append(box_uv((fx, fy + cy + ch, fw, s["below"])))
    titles = [box_uv(group_title_box(gmap[gid], rects[gid])) for gid in gmap]
    groups_uv = {gid: box_uv(r) for gid, r in rects.items()}
    borders = []  # (constant coordinate index, its value, span lo, span hi)
    for r in groups_uv.values():
        borders += [(1, r[1], r[0], r[0] + r[2]), (1, r[1] + r[3], r[0], r[0] + r[2]),
                    (0, r[0], r[1], r[1] + r[3]), (0, r[0] + r[2], r[1], r[1] + r[3])]
    room = dict(lay["labels"])  # where Graphviz (or the base) left room for each label
    whole = _union(list(foot.values()) + list(groups_uv.values()))
    frame = (whole[0], whole[0] + whole[2], whole[1], whole[1] + whole[3])  # u lo/hi, v lo/hi

    # Channels: the gaps between node and label footprints projected on u.
    spans = sorted((b[0], b[0] + b[2]) for b in list(foot.values()) + [box_uv(b) for b in room.values()])
    cols = []
    for lo, hi in spans:
        if cols and lo <= cols[-1][1] + 1:
            cols[-1][1] = max(cols[-1][1], hi)
        else:
            cols.append([lo, hi])
    gaps = [(a[1], b[0]) for a, b in zip(cols, cols[1:])]

    def side_at(nid, side):
        """(normal coordinate, lo, hi) of a side: where it sits and the span ports may use."""
        x, y, w, h = cell_xy[nid]
        extra = STACK_OFF * (shapes[nid]["stack"] - 1)
        where = xy_side[side]
        if where == "right":
            pos, lo, hi = x + w + extra, y, y + h - extra
        elif where == "left":
            pos, lo, hi = x, y, y + h
        elif where == "top":
            pos, lo, hi = y - extra, x + extra, x + w
        else:
            pos, lo, hi = y + h + shapes[nid]["below"], x, x + w
        ins = min(PORT_INSET, (hi - lo) / 4.0)
        return pos, lo + ins, hi - ins

    def constraint(nid, side, t):
        """draw.io exit/entry constraint for a port at coordinate t along the side."""
        x, y, w, h = cell_xy[nid]
        extra = STACK_OFF * (shapes[nid]["stack"] - 1)
        where = xy_side[side]
        if where == "right":
            return (1.0, (t - y) / h, extra, 0)
        if where == "left":
            return (0.0, (t - y) / h, 0, 0)
        if where == "top":
            return ((t - x) / w, 0.0, 0, -extra)
        return ((t - x) / w, 1.0, 0, shapes[nid]["below"])

    def mid(nid, side):
        _, lo, hi = side_at(nid, side)
        return (lo + hi) / 2.0

    def label_home(i):
        a = _ancestors(node_group[edges[i]["from"]], gmap)
        b = set(_ancestors(node_group[edges[i]["to"]], gmap))
        home = next((g for g in a if g in b), None)
        return set(_ancestors(home, gmap)) if home else set()

    placed, labels, chosen, port_pref = {}, {}, {}, {}

    def route_one(i, keep=None, only=False):
        e = edges[i]
        s, t = e["from"], e["to"]
        text = edge_label(e)
        others = [seg for j, segs in placed.items() if j != i for seg in segs]
        other_labels = []
        for j in range(len(edges)):
            if j == i:
                continue
            if j in placed and j in labels:
                other_labels.append(box_uv(labels[j]))
            elif j not in placed and j in room:
                other_labels.append(box_uv(room[j]))
        min_exit = MIN_END if e.get("both") else MIN_EXIT
        hit, crossc, overc, borderc = COST["hit"], COST["cross"], COST["overlap"], COST["border"]

        def grow(b, pad):
            return (b[0] - pad, b[0] + b[2] + pad, b[1] - pad, b[1] + b[3] + pad)
        statics = [grow(fb, ROUTE_PAD) for nid, fb in foot.items() if nid not in (s, t)]
        statics += [grow(b, 3) for b in other_labels + titles]
        own_s = [grow(b, 1) for b in ink[s]]
        own_t = [grow(b, 1) for b in ink[t]]
        runs_u = [(a[1], min(a[0], b[0]), max(a[0], b[0])) for a, b in others if _along_u(a, b)]
        runs_v = [(a[0], min(a[1], b[1]), max(a[1], b[1])) for a, b in others if not _along_u(a, b)]
        bord_u = [(val, lo, hi) for k, val, lo, hi in borders if k == 1]
        bord_v = [(val, lo, hi) for k, val, lo, hi in borders if k == 0]
        memo = {}

        def seg_cost(a, b, first, last):
            key = (a, b, first, last)
            c = memo.get(key)
            if c is not None:
                return c
            u1, u2 = (a[0], b[0]) if a[0] <= b[0] else (b[0], a[0])
            v1, v2 = (a[1], b[1]) if a[1] <= b[1] else (b[1], a[1])
            c = 0
            boxes = statics + ([] if first else own_s) + ([] if last else own_t)
            for bu1, bu2, bv1, bv2 in boxes:
                if u1 < bu2 and u2 > bu1 and v1 < bv2 and v2 > bv1:
                    c += hit
            c += COST["outside"] * (max(0, frame[0] - u1) + max(0, u2 - frame[1]) +
                                    max(0, frame[2] - v1) + max(0, v2 - frame[3]))
            if v2 - v1 < 0.5:      # runs along u at v1
                for val, lo, hi in bord_v:
                    if u1 < val < u2 and lo < v1 < hi:
                        c += COST["enter"]
                for val, lo, hi in bord_u:
                    if abs(v1 - val) < BORDER_GAP and min(u2, hi) - max(u1, lo) > 1:
                        c += borderc
                for val, lo, hi in runs_u:
                    if abs(v1 - val) < LINE_GAP and min(u2, hi) - max(u1, lo) > 0.5:
                        c += overc
                for val, lo, hi in runs_v:
                    if u1 < val < u2 and lo < v1 < hi:
                        c += crossc
            else:                  # runs along v at u1
                for val, lo, hi in bord_u:
                    if v1 < val < v2 and lo < u1 < hi:
                        c += COST["enter"]
                for val, lo, hi in bord_v:
                    if abs(u1 - val) < BORDER_GAP and min(v2, hi) - max(v1, lo) > 1:
                        c += borderc
                for val, lo, hi in runs_v:
                    if abs(u1 - val) < LINE_GAP and min(v2, hi) - max(v1, lo) > 0.5:
                        c += overc
                for val, lo, hi in runs_u:
                    if v1 < val < v2 and lo < u1 < hi:
                        c += crossc
            memo[key] = c
            return c

        def path_cost(path):
            n = len(path)
            c = COST["bend"] * (n - 2)
            length = 0.0
            for k in range(n - 1):
                c += seg_cost(path[k], path[k + 1], k == 0, k == n - 2)
                seg = _seglen(path[k], path[k + 1])
                length += seg
                if 0 < k < n - 2 and seg < 12:
                    c += COST["tiny_jog"]
            end, ex = _seglen(path[-2], path[-1]), _seglen(path[0], path[1])
            if end < 15:
                c += COST["short_end"]
            elif end < MIN_END:
                c += COST["end"] * (MIN_END - end)
            if ex < min(6, min_exit) or (e.get("both") and ex < 15):
                c += COST["short_exit"]
            elif ex < min_exit:
                c += COST["exit"] * (min_exit - ex)
            return c + COST["length"] * length

        pref = _center(box_uv(room[i])) if i in room else None
        sc, tc = _center(cell_xy_uv[s]), _center(cell_xy_uv[t])
        cands = []

        mids = {(nid, side): mid(nid, side) for nid in (s, t) for side in ("u+", "u-", "v+", "v-")}
        prune = [True]  # drop routes that hit something, unless nothing else is left

        def fits(a, b, first, last):
            return not prune[0] or seg_cost(a, b, first, last) < hit

        def add(path, ss, ts):
            path = [(float(u), float(v)) for u, v in path]
            if prune[0] and any(seg_cost(path[k], path[k + 1], k == 0, k == len(path) - 2) >= hit
                                for k in range(len(path) - 1)):
                return
            st = path[0][1] if ss[0] == "u" else path[0][0]
            tt = path[-1][1] if ts[0] == "u" else path[-1][0]
            off = (abs(st - port_pref.get((i, 0, ss), mids[(s, ss)])) +
                   abs(tt - port_pref.get((i, 1, ts), mids[(t, ts)])))
            cands.append((path_cost(path) + COST["port"] * off, len(cands), path, ss, ts, st, tt))

        def jogs(ax, lo, hi, step=6):
            """Where a jog may cross the line between two runs: inside channels first."""
            if ax == 1:
                return _samples(lo, hi, [(lo + hi) / 2.0], step)
            js = set()
            for glo, ghi in gaps:
                a, b = max(glo + 4, lo), min(ghi - 4, hi)
                if b >= a:
                    js.update(_samples(a, b, [(glo + ghi) / 2.0], step))
            return sorted(js) or _samples(lo, hi, [(lo + hi) / 2.0], step)

        def generate(min_end, min_ex, more):
            lpref = pref or ((sc[0] + tc[0]) / 2.0, (sc[1] + tc[1]) / 2.0)
            for ax, (p, m) in ((0, ("u+", "u-")), (0, ("u-", "u+")), (1, ("v+", "v-")), (1, ("v-", "v+"))):
                # Straight and Z routes between facing sides.
                spos, slo, shi = side_at(s, p)
                tpos, tlo, thi = side_at(t, m)
                d = 1 if p[1] == "+" else -1
                if (tpos - spos) * d < min_end:
                    continue

                def pt(along, across):
                    return (along, across) if ax == 0 else (across, along)
                lo, hi = max(slo, tlo), min(shi, thi)
                for w in _samples(lo, hi, [(lo + hi) / 2.0, lpref[1 - ax]]):
                    add([pt(spos, w), pt(tpos, w)], p, m)
                w1s = _samples(slo, shi, [sc[1 - ax], tc[1 - ax], lpref[1 - ax]], 8)
                w2s = _samples(tlo, thi, [tc[1 - ax], sc[1 - ax], lpref[1 - ax]], 8)
                jlo, jhi = sorted((spos + d * min_ex, tpos - d * min_end))
                for j in jogs(ax, jlo, jhi):
                    ok1 = [w for w in w1s if fits(pt(spos, w), pt(j, w), True, False)]
                    ok2 = [w for w in w2s if fits(pt(j, w), pt(tpos, w), False, True)]
                    for w1 in ok1:
                        for w2 in ok2:
                            if abs(w1 - w2) >= 1:
                                add([pt(spos, w1), pt(j, w1), pt(j, w2), pt(tpos, w2)], p, m)
                if more and ax == 0:
                    # Two jogs, for a middle run that has to dodge something.
                    wms = set(_samples(min(sc[1], tc[1]) - 200, max(sc[1], tc[1]) + 200, [lpref[1]], 12))
                    wms.update(int(round(to_uv(*q)[1])) for q in lay["poly"].get(i, []))
                    for b in list(foot.values()) + other_labels + titles:
                        wms.update((int(b[1] - ROUTE_PAD - 4), int(b[1] + b[3] + ROUTE_PAD + 4)))
                    jm = [(glo + ghi) / 2.0 for glo, ghi in gaps if jlo <= (glo + ghi) / 2.0 <= jhi]
                    for j1 in jm:
                        for j2 in jm:
                            if (j2 - j1) * d < 12:
                                continue
                            for w1 in w1s[::2]:
                                for w2 in w2s[::2]:
                                    for wm in sorted(wms):
                                        add([pt(spos, w1), pt(j1, w1), pt(j1, wm), pt(j2, wm),
                                             pt(j2, w2), pt(tpos, w2)], p, m)
            # L routes: leave on one axis, enter on the other.
            for p in ("u+", "u-", "v+", "v-"):
                spos, slo, shi = side_at(s, p)
                ax = 0 if p[0] == "u" else 1
                d = 1 if p[1] == "+" else -1
                for m in (("v-", "v+") if ax == 0 else ("u-", "u+")):
                    tpos, tlo, thi = side_at(t, m)
                    dm = 1 if m[1] == "-" else -1  # direction of the final run
                    for w in _samples(slo, shi, [tc[1 - ax], sc[1 - ax], lpref[1 - ax]]):
                        if (tpos - w) * dm < min_end:
                            continue
                        for q in _samples(tlo, thi, [tc[ax], lpref[ax]]):
                            if (q - spos) * d < min_ex:
                                continue
                            if ax == 0:
                                add([(spos, w), (q, w), (q, tpos)], p, m)
                            else:
                                add([(w, spos), (w, q), (tpos, q)], p, m)
            if not more:
                return
            # U routes: leave and enter on sides that face the same way, around both.
            for ax, p in ((0, "u+"), (0, "u-"), (1, "v+"), (1, "v-")):
                spos, slo, shi = side_at(s, p)
                tpos, tlo, thi = side_at(t, p)
                d = 1 if p[1] == "+" else -1
                base = max(spos * d + min_ex, tpos * d + min_end) * d
                ws = jogs(ax, min(base, base + 160 * d), max(base, base + 160 * d), 8)

                def pt(along, across):
                    return (along, across) if ax == 0 else (across, along)
                for w in ws:
                    a_s = [a for a in _samples(slo, shi, [sc[1 - ax], tc[1 - ax], lpref[1 - ax]], 8)
                           if fits(pt(spos, a), pt(w, a), True, False)]
                    b_s = [b for b in _samples(tlo, thi, [tc[1 - ax], sc[1 - ax], lpref[1 - ax]], 8)
                           if fits(pt(w, b), pt(tpos, b), False, True)]
                    for a in a_s:
                        for b in b_s:
                            if abs(a - b) >= 12:
                                add([pt(spos, a), pt(w, a), pt(w, b), pt(tpos, b)], p, p)

        label_for = labeler(i, others, other_labels) if text else None

        def pick():
            cands.sort()
            best, seen = None, set()
            for cost, _, path, ss, ts, st, tt in cands:
                if best is not None and cost >= best[0]:
                    break
                key = tuple(path)
                if key in seen:
                    continue
                seen.add(key)
                if len(seen) > 400:
                    break
                lc, at = label_for(path) if text else (0.0, None)
                if best is None or cost + lc < best[0]:
                    best = (cost + lc, path, ss, ts, st, tt, at)
            return best

        if keep:
            prune[0] = False
            add(keep["path"], keep["ss"], keep["ts"])
            prune[0] = True
            if only:
                return pick()[0]
        generate(MIN_END, min_exit, False)
        best = pick()
        if best is None or best[0] >= crossc:
            generate(MIN_END, min_exit, True)
            best = pick()
        if best is None or best[0] >= hit:
            prune[0] = False
            generate(2, 2, True)
            best = pick()
        return {"cost": best[0], "path": best[1], "ss": best[2], "ts": best[3],
                "st": best[4], "tt": best[5], "label_at": best[6]}

    allowed = {i: label_home(i) for i in range(len(edges))}

    def labeler(i, others, other_labels):
        """Return label_for(path) -> (cost, centre) for edge i against the current state."""
        w, h = label_size(edge_label(edges[i]))
        lu, lv = box_uv((0, 0, w, h))[2:]
        if i in room:
            pref = _center(box_uv(room[i]))
        else:
            pref = tuple((p + q) / 2.0 for p, q in zip(_center(cell_xy_uv[edges[i]["from"]]),
                                                       _center(cell_xy_uv[edges[i]["to"]])))
        memo = {}

        def box_at(c):
            return (c[0] - lu / 2.0, c[1] - lv / 2.0, lu, lv)

        def cost_at(c):
            box = box_at(c)
            n = 0
            pad4 = (box[0] - 4, box[1] - 4, box[2] + 8, box[3] + 8)
            n += sum(1 for fb in foot.values() if _overlap(pad4, fb))
            n += sum(1 for lb in other_labels if _overlap(box, lb, 6))
            n += sum(1 for tb in titles if _overlap(box, tb, 2))
            n += sum(1 for a, b in others if _seg_hits(a, b, box, 2))
            for gid, r in groups_uv.items():
                if gid in allowed[i]:
                    if not (r[0] + 2 <= box[0] and box[0] + box[2] <= r[0] + r[2] - 2 and
                            r[1] + 2 <= box[1] and box[1] + box[3] <= r[1] + r[3] - 2):
                        n += 1
                elif _overlap(box, r):
                    n += 1
            return n * COST["hit"]

        def on_segment(a, b, last, own=()):
            """Cheapest spot on segment a-b, keeping clear of bends and of the arrowhead."""
            ax = 0 if _along_u(a, b) else 1
            ext = lu if ax == 0 else lv
            lo, hi = sorted((a[ax], b[ax]))
            end_lo = MIN_END + 4 if (last and b[ax] < a[ax]) else LABEL_END
            end_hi = MIN_END + 4 if (last and b[ax] > a[ax]) else LABEL_END
            m_lo, m_hi = lo + ext / 2.0 + end_lo, hi - ext / 2.0 - end_hi
            if m_hi < m_lo:
                return None
            base = 0.0 if ax == 0 else COST["label_across"]
            ts = _samples(m_lo, m_hi, [pref[ax], (m_lo + m_hi) / 2.0], 6)
            ts.sort(key=lambda t: abs(t - pref[ax]))
            best = None
            for t in ts:
                c = (t, a[1]) if ax == 0 else (a[0], t)
                dist = COST["label"] * (abs(c[0] - pref[0]) + abs(c[1] - pref[1])) + base
                if best is not None and dist >= best[0]:
                    break
                total = dist + cost_at(c) + COST["hit"] * sum(
                    1 for p, q in own if _seg_hits(p, q, box_at(c), 2))
                if best is None or total < best[0]:
                    best = (total, c)
            return best

        def label_for(path):
            segs = list(zip(path, path[1:]))
            found = []
            for k, (a, b) in enumerate(segs):
                key = (a, b, k == len(segs) - 1)
                if key not in memo:
                    memo[key] = on_segment(*key)
                if memo[key] is not None:
                    found.append((memo[key], k))
            found.sort()
            for (cost, c), k in found:
                own = [sg for kk, sg in enumerate(segs) if kk != k]
                if not any(_seg_hits(p, q, box_at(c), 2) for p, q in own):
                    return cost, c
                redo = on_segment(segs[k][0], segs[k][1], k == len(segs) - 1, own)
                if redo is not None and redo[0] < COST["hit"]:
                    return redo
            if found:
                return found[0][0][0] + COST["hit"], found[0][0][1]
            a, b = max(segs, key=lambda sb: _seglen(*sb))  # no segment is long enough
            c = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            return 2 * COST["hit"] + cost_at(c), c
        return label_for

    cell_xy_uv = {nid: box_uv(b) for nid, b in cell_xy.items()}

    def commit(i, r):
        chosen[i] = r
        p = r["path"]
        placed[i] = list(zip(p, p[1:]))
        if r["label_at"] is not None:
            w, h = label_size(edge_label(edges[i]))
            x, y = to_xy(*r["label_at"])
            labels[i] = (x - w / 2.0, y - h / 2.0, w, h)

    def straight_fits(i):
        s, t = edges[i]["from"], edges[i]["to"]
        for p, m in (("u+", "u-"), ("u-", "u+"), ("v+", "v-"), ("v-", "v+")):
            spos, slo, shi = side_at(s, p)
            tpos, tlo, thi = side_at(t, m)
            if (tpos - spos) * (1 if p[1] == "+" else -1) >= MIN_END and min(shi, thi) >= max(slo, tlo):
                return True
        return False

    order = sorted(range(len(edges)), key=lambda i: (not straight_fits(i), i))
    def plan_ports():
        """Order the ports on every shared side so the routes leaving it nest without
        crossing, packed around the middle of the side only as far as they need."""
        sides = {}
        for i, r in chosen.items():
            for end in (0, 1):
                path = r["path"] if end == 0 else r["path"][::-1]
                side = r["ss"] if end == 0 else r["ts"]
                nid = edges[i]["from"] if end == 0 else edges[i]["to"]
                k = 1 if side[0] == "u" else 0  # coordinate along the side
                turn = 0 if len(path) < 3 else (1 if path[2][k] > path[1][k] else -1)
                run = _seglen(path[0], path[1])
                # Routes turning toward -k go first, shortest run outermost; straight ones
                # keep their order; routes turning toward +k go last, shortest outermost.
                key = (0, run) if turn < 0 else (1, path[0][k]) if turn == 0 else (2, -run)
                sides.setdefault((nid, side), []).append((key, i, end))
        port_pref.clear()
        for (nid, side), lst in sides.items():
            if len(lst) < 2:
                continue
            lst.sort()
            _, lo, hi = side_at(nid, side)
            n = len(lst)
            gap = min(LINE_GAP + 2, (hi - lo) / (n - 1))
            for j, (_, i, end) in enumerate(lst):
                port_pref[(i, end, side)] = (lo + hi) / 2.0 + (j - (n - 1) / 2.0) * gap

    def route_all():
        placed.clear()
        labels.clear()
        chosen.clear()
        for i in order:
            commit(i, route_one(i))
        return sum(r["cost"] for r in chosen.values())

    best = (route_all(), dict(chosen), dict(labels))
    # Plan ports from what each edge would take on its own, then from each result.
    placed.clear()
    labels.clear()
    chosen.clear()
    for i in order:
        chosen[i] = route_one(i)
    for _ in range(3):
        plan_ports()
        total = route_all()
        if total < best[0] - 1e-6:
            best = (total, dict(chosen), dict(labels))
    chosen.clear()
    chosen.update(best[1])
    labels.clear()
    labels.update(best[2])
    placed.clear()
    placed.update({i: list(zip(r["path"], r["path"][1:])) for i, r in chosen.items()})
    plan_ports()
    for i in order:  # once more each, against all the others
        old = chosen[i]
        del placed[i]
        labels.pop(i, None)
        commit(i, route_one(i, keep=old))

    def score():
        return sum(route_one(i, keep=chosen[i], only=True) for i in order)

    def crossing_pairs():
        out = []
        for x, i in enumerate(order):
            for j in order[x + 1:]:
                if any(_seg_meet(a, b, c, d) == "cross" for a, b in placed[i] for c, d in placed[j]):
                    out.append((i, j))
        return out

    # Sequential routing cannot untangle two edges that each block the other's
    # crossing-free route; rip up both and route them again in either order.
    for _ in range(2):
        pairs = crossing_pairs()
        if not pairs:
            break
        improved = False
        for i, j in pairs:
            base = score()
            saved = (dict(chosen), dict(labels), dict(placed))
            for first, second in ((i, j), (j, i)):
                for k in (first, second):
                    del placed[k]
                    labels.pop(k, None)
                commit(first, route_one(first))
                commit(second, route_one(second))
                old = chosen[first]
                del placed[first]
                labels.pop(first, None)
                commit(first, route_one(first, keep=old))
                if score() < base - 1e-6:
                    improved = True
                    break
                for d, v in zip((chosen, labels, placed), saved):
                    d.clear()
                    d.update(v)
        if not improved:
            break

    routes = []
    for i, e in enumerate(edges):
        r = chosen[i]
        path = _simplify(r["path"])
        label_at = r["label_at"]
        rel_x = 0.0
        if label_at is not None:
            total, upto, found = 0.0, 0.0, False
            for a, b in zip(path, path[1:]):
                if not found and _on_segment(label_at, a, b):
                    upto = total + _seglen(label_at, a)
                    found = True
                total += _seglen(a, b)
            if found and total > 0:
                rel_x = 2.0 * upto / total - 1.0
        routes.append({"source": constraint(e["from"], r["ss"], r["st"]),
                       "target": constraint(e["to"], r["ts"], r["tt"]),
                       "points": [to_xy(u, v) for u, v in path[1:-1]], "label_x": rel_x})
    lay["labels"] = labels
    return routes


def _on_segment(p, a, b):
    return (min(a[0], b[0]) - 0.5 <= p[0] <= max(a[0], b[0]) + 0.5 and
            min(a[1], b[1]) - 0.5 <= p[1] <= max(a[1], b[1]) + 0.5)


def _simplify(path):
    out = [path[0]]
    for p in path[1:]:
        if abs(p[0] - out[-1][0]) < 0.5 and abs(p[1] - out[-1][1]) < 0.5:
            continue
        out.append(p)
    # drop interior points that sit on a straight line
    res = [out[0]]
    for j in range(1, len(out) - 1):
        a, b, c = res[-1], out[j], out[j + 1]
        if (abs(a[0] - b[0]) < 0.5 and abs(b[0] - c[0]) < 0.5) or \
           (abs(a[1] - b[1]) < 0.5 and abs(b[1] - c[1]) < 0.5):
            continue
        res.append(b)
    res.append(out[-1])
    return res


# ---------------------------------------------------------------------------
# draw.io XML

def group_rect(g, bb):
    """Visible rectangle of a group inside its Graphviz cluster box."""
    x, y, w, h = bb
    off = STACK_OFF * (g.get("stack", 1) - 1)
    return (x, y + off, w - off, h - off)


class Cells:
    def __init__(self):
        self.items = []

    def vertex(self, cid, value, style, parent, box):
        x, y, w, h = _r(box)
        self.items.append(
            f'<mxCell id={quoteattr(cid)} value={quoteattr(value)} style={quoteattr(style)} '
            f'vertex="1" parent={quoteattr(parent)}>'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def edge(self, cid, value, style, parent, source, target, points=(), label_x=0.0):
        geo_x = f' x="{label_x:.4f}"' if abs(label_x) > 1e-4 else ""
        pts = ""
        if points:
            pts = ('<Array as="points">' + "".join(
                f'<mxPoint x="{int(round(x))}" y="{int(round(y))}"/>' for x, y in points) + "</Array>")
        self.items.append(
            f'<mxCell id={quoteattr(cid)} value={quoteattr(value)} style={quoteattr(style)} '
            f'edge="1" parent={quoteattr(parent)} source={quoteattr(source)} target={quoteattr(target)}>'
            f'<mxGeometry{geo_x} relative="1" as="geometry">{pts}</mxGeometry></mxCell>')


def gid_of(g):
    return "g-" + g


def nid_of(n):
    return "n-" + n


def wants_legend(spec):
    styles = {e["style"] for e in spec["edges"]}
    return spec["legend"] == "auto" and styles == {"solid", "dashed"}


def _constraint(prefix, c):
    ex, ey, dx, dy = c
    out = f"{prefix}X={ex:.6g};{prefix}Y={ey:.6g};{prefix}Perimeter=0;"
    if dx:
        out += f"{prefix}Dx={dx};"
    if dy:
        out += f"{prefix}Dy={dy};"
    return out


def build_drawio(spec, lay, shapes, routes):
    gmap = {g["id"]: g for g in spec["groups"]}
    rects = {gid: group_rect(gmap[gid], lay["groups"][gid]) for gid in gmap}
    cells = Cells()

    def origin(parent_gid):
        if parent_gid is None:
            return (0.0, 0.0)
        return rects[parent_gid][:2]

    def rel(box, parent_gid):
        ox, oy = origin(parent_gid)
        return (box[0] - ox, box[1] - oy, box[2], box[3])

    def parent_cell(parent_gid):
        return gid_of(parent_gid) if parent_gid else "1"

    # Parents before children; declaration order within a depth.
    depth = {gid: len(_ancestors(gid, gmap)) for gid in gmap}
    ordered = sorted(spec["groups"], key=lambda g: depth[g["id"]])
    for g in ordered:
        gid, parent = g["id"], g.get("parent")
        r = rects[gid]
        stack = g.get("stack", 1)
        for k in range(stack - 1, 0, -1):
            copy = (r[0] + STACK_OFF * k, r[1] - STACK_OFF * k, r[2], r[3])
            cells.vertex(f"{gid_of(gid)}-stack-{k}", "",
                         group_style(g, gmap).replace(CONTAINER, "html=1;") + "stackCopy=1;",
                         parent_cell(parent), rel(copy, parent))
        cells.vertex(gid_of(gid), escape(g["label"]), group_style(g, gmap), parent_cell(parent), rel(r, parent))
        if g["type"] == "eks-cluster":
            cells.vertex(f"{gid_of(gid)}-icon", "", EKS_BADGE_STYLE + "decorative=1;", gid_of(gid), (8, 6, 24, 24))

    for n in spec["nodes"]:
        nid, parent = n["id"], n.get("group")
        s = shapes[nid]
        fx, fy = lay["nodes"][nid][:2]
        cx, cy, cw, ch = s["cell"]
        main = (fx + cx, fy + cy, cw, ch)
        for k in range(s["stack"] - 1, 0, -1):
            copy = (main[0] + STACK_OFF * k, main[1] - STACK_OFF * k, cw, ch)
            cells.vertex(f"{nid_of(nid)}-stack-{k}", "", s["style"] + "stackCopy=1;",
                         parent_cell(parent), rel(copy, parent))
        cells.vertex(nid_of(nid), s["value"], s["style"], parent_cell(parent), rel(main, parent))

    for i, e in enumerate(spec["edges"]):
        r = routes[i]
        style = EDGE_STYLE + _constraint("exit", r["source"]) + _constraint("entry", r["target"])
        if e["style"] == "dashed":
            style += "dashed=1;dashPattern=6 4;"
        if e.get("both"):
            style += "startArrow=block;startFill=1;startSize=6;"
        cells.edge(f"e{i + 1}-{e['from']}-{e['to']}", escape(edge_label(e)), style, "1",
                   nid_of(e["from"]), nid_of(e["to"]), r["points"], r["label_x"])

    if wants_legend(spec):
        add_legend(cells, spec, lay, shapes, rects)

    body = "\n        ".join(cells.items)
    return ('<mxfile host="draw.py" agent="draw.py" version="1">\n'
            f'  <diagram id={quoteattr(spec["id"])} name={quoteattr(spec["id"])}>\n'
            '    <mxGraphModel grid="1" gridSize="10" guides="1" tooltips="1" connect="1" '
            'arrows="1" fold="1" page="0" pageScale="1" math="0" shadow="0" background="#FFFFFF">\n'
            '      <root>\n'
            '        <mxCell id="0"/>\n'
            '        <mxCell id="1" parent="0"/>\n'
            f'        {body}\n'
            '      </root>\n'
            '    </mxGraphModel>\n'
            '  </diagram>\n'
            '</mxfile>\n')


def content_bounds(spec, lay, shapes, rects):
    boxes = []
    for n in spec["nodes"]:
        fx, fy, fw, fh = lay["nodes"][n["id"]]
        boxes.append((fx, fy, fw, fh))
    for g in spec["groups"]:
        boxes.append(lay["groups"][g["id"]])
    return _union(boxes)


def add_legend(cells, spec, lay, shapes, rects):
    rows = (("Data or call", ""), ("Watch or notify", "dashed=1;dashPattern=6 4;"))
    w = int(round(36 + 8 + max(text_width(t, 11) for t, _ in rows) + 16))
    h = 12 + 20 * len(rows)
    bx, by, bw, bh = content_bounds(spec, lay, shapes, rects)
    box = (bx + bw - w, by + bh + 12, w, h)
    cells.vertex("legend", "", LEGEND_BOX_STYLE, "1", box)
    for i, (text, dash) in enumerate(rows):
        cells.vertex(f"legend-{i + 1}", escape(text), LEGEND_LINE_STYLE + dash, "legend",
                     (10, 8 + 20 * i, 36, 16))


# ---------------------------------------------------------------------------
# External tools

def drawio_bin():
    cand = [os.environ.get("DRAWIO_BIN"), "/Applications/draw.io.app/Contents/MacOS/draw.io",
            shutil.which("drawio"), shutil.which("draw.io")]
    for c in cand:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def headless_args():
    """Return the flags draw.io needs on Linux without a display."""
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return ["--ozone-platform=headless", "--disable-gpu"]
    return []


def run_drawio(args, what):
    exe = drawio_bin()
    if not exe:
        sys.exit(f"draw.py: draw.io desktop CLI not found; needed to {what}. "
                 "Install draw.io or set DRAWIO_BIN.")
    env = dict(os.environ, DRAWIO_DISABLE_UPDATE="true")
    res = subprocess.run([exe, "--no-sandbox", *headless_args(), *args], capture_output=True, env=env, timeout=300)
    return res


def export_png(drawio_path, png_path):
    if os.path.exists(png_path):
        os.remove(png_path)
    res = run_drawio(["-x", "-f", "png", "-e", "-s", "2", "-b", "20", "-o", png_path, drawio_path],
                     "export PNG")
    if res.returncode != 0 or not os.path.isfile(png_path) or os.path.getsize(png_path) == 0:
        sys.exit(f"draw.py: draw.io PNG export failed for {drawio_path}:\n"
                 + (res.stdout + res.stderr).decode(errors="replace"))


def make_preview(drawio_path, png_path, preview_path):
    """Write an 800px-wide PNG with sips, or with draw.io where there is no sips."""
    sips = shutil.which("sips")
    if not sips:
        if os.path.exists(preview_path):
            os.remove(preview_path)
        res = run_drawio(["-x", "-f", "png", "--width", "800", "-o", preview_path, drawio_path], "export the preview")
        if res.returncode != 0 or not os.path.isfile(preview_path):
            print("draw.py: warning: preview export failed: "
                  + (res.stdout + res.stderr).decode(errors="replace"), file=sys.stderr)
            return False
        return True
    res = subprocess.run([sips, "--resampleWidth", "800", png_path, "--out", preview_path],
                         capture_output=True)
    if res.returncode != 0:
        print("draw.py: warning: sips failed: " + res.stderr.decode(errors="replace"), file=sys.stderr)
        return False
    return True


def kube_diagrams_bin():
    venv_bin = os.path.dirname(sys.executable)
    for c in (os.environ.get("KUBE_DIAGRAMS"), os.path.join(venv_bin, "kube-diagrams"),
              shutil.which("kube-diagrams")):
        if c and os.path.isfile(c):
            return c
    return None


def render_k8s(spec, spec_path, out_dir):
    exe = kube_diagrams_bin()
    if not exe:
        sys.exit("draw.py: kube-diagrams not found; install KubeDiagrams in the skill venv "
                 "or set KUBE_DIAGRAMS")
    spec_dir = os.path.dirname(os.path.abspath(spec_path))
    manifests = [os.path.join(spec_dir, m) for m in spec["manifests"]]
    out = os.path.join(out_dir, spec["id"] + ".drawio")
    env = dict(os.environ)
    # kube-diagrams shells out to graphviz2drawio, which lives next to it in the venv.
    env["PATH"] = os.path.dirname(exe) + os.pathsep + env.get("PATH", "")
    # KubeDiagrams writes fixed /tmp/drawio.* scratch files, so runs must be serial.
    lock_path = os.path.join(tempfile.gettempdir(), "draw-skill-kube-diagrams.lock")
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        res = subprocess.run([exe, "-o", out, *manifests], capture_output=True, env=env, timeout=300)
    if res.returncode != 0 or not os.path.isfile(out):
        sys.exit("draw.py: kube-diagrams failed:\n" + (res.stdout + res.stderr).decode(errors="replace"))
    with open(out, encoding="utf-8") as f:
        xml = f.read()
    xml = xml.replace("face='Sans-Serif'", "face='Helvetica'")
    xml = re.sub(r'\bstyle="([^"]*)"', lambda m: 'style="%s"' % (
        m.group(1) if "fontFamily=" in m.group(1) else m.group(1).rstrip(";") + ";" + FONT), xml)
    with open(out, "w", encoding="utf-8") as f:
        f.write(xml)
    return out


MERMAID_COLORS = {"#9370DB": INK, "#ECECFF": "#FFFFFF", "#333333": INK, "#E8E8E88D": "#FFFFFF",
                  "#E8E8E8": "#FFFFFF", "#F4F4F4": "#FFFFFF", "#EAEAEA": "#FFFFFF"}


def restyle_mermaid(xml):
    """Bring draw.io's Mermaid import closer to the house style."""
    def fix(style):
        style = re.sub(r"light-dark\(([^,()]+),[^()]*\)", r"\1", style)
        for old, new in MERMAID_COLORS.items():
            style = re.sub(re.escape(old) + r"(?![0-9A-Fa-f])", new, style, flags=re.I)
        style = re.sub(r"fontFamily=[^;]*;?", "", style)
        style = re.sub(r"fontSize=(\d+(\.\d+)?)", lambda m: "fontSize=12" if float(m.group(1)) > 12
                       else m.group(0), style)
        if style and not style.endswith(";"):
            style += ";"
        return style + FONT

    def attr(m):
        return f'{m.group(1)}="{fix(m.group(2))}"'
    xml = re.sub(r'\b(style|mermaidBaseStyle)="([^"]*)"', attr, xml)
    return xml


def render_mermaid(spec, out_dir):
    mmd = os.path.join(out_dir, spec["id"] + ".mmd")
    out = os.path.join(out_dir, spec["id"] + ".drawio")
    with open(mmd, "w", encoding="utf-8") as f:
        f.write(spec["mermaid"].rstrip("\n") + "\n")
    tmp = out + ".tmp.drawio"
    if os.path.exists(tmp):
        os.remove(tmp)
    res = run_drawio(["-x", "-f", "xml", "-u", "-o", tmp, mmd], "convert Mermaid to draw.io")
    text = ""
    if os.path.isfile(tmp):
        with open(tmp, encoding="utf-8") as f:
            text = f.read()
        os.remove(tmp)
    if res.returncode != 0 or "<mxGraphModel" not in text or text.count("<mxCell") < 3:
        msg = (res.stdout + res.stderr).decode(errors="replace")
        msg = "\n".join(line for line in msg.splitlines() if "sandbox" not in line.lower())
        sys.exit(f"draw.py: draw.io could not convert the Mermaid source in {mmd} to an editable "
                 f"diagram:\n{msg.strip() or '(no output)'}")
    text = re.sub(r'<diagram id="[^"]*" name="[^"]*"',
                  f'<diagram id={quoteattr(spec["id"])} name={quoteattr(spec["id"])}', text, count=1)
    text = restyle_mermaid(text)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    return out


# ---------------------------------------------------------------------------
# Manifest and driver

def write_manifest(out_dir, spec, files):
    path = os.path.join(out_dir, "diagrams.json")
    entries = []
    if os.path.isfile(path):
        try:
            with open(path, encoding="utf-8") as f:
                entries = json.load(f).get("diagrams", [])
        except (ValueError, AttributeError):
            print(f"draw.py: warning: replacing unreadable {path}", file=sys.stderr)
    entry = {"id": spec["id"], "kind": spec["kind"], "drawio": files.get("drawio"),
             "png": files.get("png"), "preview": files.get("preview"), "alt": spec["alt"],
             "caption": spec.get("caption"), "question": spec["question"]}
    entries = [e for e in entries if e.get("id") != spec["id"]] + [entry]
    entries.sort(key=lambda e: e.get("id", ""))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"diagrams": entries}, f, indent=2, ensure_ascii=False)
        f.write("\n")


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def generate(spec_path, out_dir):
    """Write <id>.drawio (and layout.json for layout kinds). Return (spec, drawio path)."""
    spec = load_spec(spec_path)
    os.makedirs(out_dir, exist_ok=True)
    if spec["kind"] in LAYOUT_KINDS:
        shapes = {n["id"]: node_shape(n, spec["direction"]) for n in spec["nodes"]}
        lay = compute_layout(spec, spec_path, out_dir, shapes)
        routes = route_edges(spec, lay, shapes)
        drawio = os.path.join(out_dir, spec["id"] + ".drawio")
        write_text(drawio, build_drawio(spec, lay, shapes, routes))
        write_text(os.path.join(out_dir, spec["id"] + ".layout.json"),
                   json.dumps(layout_json(spec, lay, spec_digest(spec_path)), indent=1, sort_keys=True) + "\n")
    elif spec["kind"] == "k8s-topology":
        drawio = render_k8s(spec, spec_path, out_dir)
    else:
        drawio = render_mermaid(spec, out_dir)
    return spec, drawio


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a /draw diagram spec to .drawio and PNG.")
    ap.add_argument("spec", help="path to the YAML spec")
    ap.add_argument("--out", help="output directory (default: the spec's directory)")
    ap.add_argument("--no-render", action="store_true", help="write .drawio only; skip PNG export")
    args = ap.parse_args(argv)
    out_dir = os.path.abspath(args.out or os.path.dirname(os.path.abspath(args.spec)))
    try:
        spec, drawio = generate(args.spec, out_dir)
    except SpecError as e:
        print(str(e), file=sys.stderr)
        return 2
    files = {"drawio": os.path.basename(drawio)}
    stem = os.path.join(out_dir, spec["id"])
    if not args.no_render:
        export_png(drawio, stem + ".png")
        files["png"] = spec["id"] + ".png"
        if make_preview(drawio, stem + ".png", stem + ".preview.png"):
            files["preview"] = spec["id"] + ".preview.png"
    else:
        for key, suffix in (("png", ".png"), ("preview", ".preview.png")):
            if os.path.isfile(stem + suffix):
                files[key] = spec["id"] + suffix
    write_manifest(out_dir, spec, files)
    for key in ("drawio", "png", "preview"):
        if files.get(key):
            print(os.path.join(out_dir, files[key]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
