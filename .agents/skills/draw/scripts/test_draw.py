#!/usr/bin/env python3
"""Tests for draw.py. Run with the skill venv:

    ~/.local/share/draw-skill/venv/bin/python -m unittest scripts/test_draw.py
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import draw  # noqa: E402

EXAMPLES = os.path.join(HERE, "examples")
ARCH = os.path.join(EXAMPLES, "store-architecture.yaml")
FLOW = os.path.join(EXAMPLES, "order-flow.yaml")

MINIMAL = {
    "id": "mini",
    "kind": "architecture",
    "question": "What calls what?",
    "alt": "A calls B.",
    "nodes": [{"id": "a", "icon": "box", "label": "A"}, {"id": "b", "icon": "aws:lambda", "label": "B"}],
    "edges": [{"from": "a", "to": "b", "label": "Calls"}],
}


def write_yaml(dirpath, name, data):
    import yaml
    path = os.path.join(dirpath, name)
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, sort_keys=False)
    return path


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def run_main(args):
    """Run draw.main quietly; return its exit code."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            return draw.main(args)
        except SystemExit as e:  # tool failures exit with a message
            return e.code


def cells(drawio_path):
    root = ET.parse(drawio_path).getroot()
    return {c.get("id"): c for c in root.iter("mxCell")}


def style_map(style):
    out = {}
    for part in (style or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
        elif part:
            out[part] = ""
    return out


def problems(spec):
    try:
        draw.validate(spec, "spec.yaml")
    except draw.SpecError as e:
        return e.problems
    return []


class ValidationTest(unittest.TestCase):
    def spec(self, **changes):
        s = json.loads(json.dumps(MINIMAL))
        s.update(changes)
        return s

    def assertProblem(self, spec, fragment):
        found = problems(spec)
        self.assertTrue(any(fragment in p for p in found), f"{fragment!r} not in {found}")

    def test_minimal_spec_is_valid(self):
        self.assertEqual(problems(self.spec()), [])

    def test_missing_required_fields(self):
        for key in ("id", "kind", "question", "alt"):
            s = self.spec()
            del s[key]
            self.assertProblem(s, f"missing required field '{key}'")

    def test_unknown_node_in_edge(self):
        s = self.spec(edges=[{"from": "a", "to": "ghost"}])
        self.assertProblem(s, "'to' references unknown node 'ghost'")

    def test_edge_to_group_gets_hint(self):
        s = self.spec(groups=[{"id": "g", "type": "generic", "label": "G"}],
                      edges=[{"from": "a", "to": "g"}])
        self.assertProblem(s, "that is a group")

    def test_unknown_group_parent(self):
        s = self.spec(groups=[{"id": "g", "type": "account", "label": "G", "parent": "nope"}])
        self.assertProblem(s, "unknown parent group 'nope'")

    def test_unknown_node_group(self):
        s = self.spec()
        s["nodes"][0]["group"] = "nope"
        self.assertProblem(s, "unknown group 'nope'")

    def test_bad_icon_names(self):
        s = self.spec()
        s["nodes"][0]["icon"] = "aws:not_a_service"
        self.assertProblem(s, "unknown AWS4 icon 'aws:not_a_service'")
        s["nodes"][0]["icon"] = "k8s:nope"
        self.assertProblem(s, "unknown Kubernetes icon 'k8s:nope'")
        s["nodes"][0]["icon"] = "circle"
        self.assertProblem(s, "must be aws:<name>, k8s:<name>, box, external, or actor")

    def test_valid_icon_names(self):
        s = self.spec()
        for icon in ("aws:eks", "aws:resource_access_manager", "k8s:deploy", "k8s:pod", "actor", "external"):
            s["nodes"][0]["icon"] = icon
            self.assertEqual(problems(s), [], icon)

    def test_nesting_deeper_than_four(self):
        groups = [{"id": "g1", "type": "account", "label": "1"}]
        for k in range(2, 6):
            groups.append({"id": f"g{k}", "type": "generic", "label": str(k), "parent": f"g{k - 1}"})
        self.assertProblem(self.spec(groups=groups), "nesting depth 5 exceeds 4")
        self.assertEqual(problems(self.spec(groups=groups[:4])), [])

    def test_parent_cycle(self):
        groups = [{"id": "x", "type": "generic", "label": "X", "parent": "y"},
                  {"id": "y", "type": "generic", "label": "Y", "parent": "x"}]
        self.assertProblem(self.spec(groups=groups), "parent cycle")

    def test_bad_values(self):
        self.assertProblem(self.spec(kind="pie"), "kind 'pie' must be one of")
        self.assertProblem(self.spec(id="Not Kebab"), "must be kebab-case")
        self.assertProblem(self.spec(direction="RL"), "direction 'RL' must be LR or TB")
        self.assertProblem(self.spec(colour="red"), "unknown field 'colour'")
        self.assertProblem(self.spec(edges=[{"from": "a", "to": "b", "style": "dotted"}]),
                           "style 'dotted' must be solid or dashed")
        self.assertProblem(self.spec(edges=[{"from": "a", "to": "a"}]), "self-loop")
        dup = self.spec()
        dup["nodes"].append({"id": "a", "icon": "box", "label": "Again"})
        self.assertProblem(dup, "duplicate id")

    def test_kind_specific_fields(self):
        self.assertProblem({"id": "k", "kind": "k8s-topology", "question": "q", "alt": "a"},
                           "needs 'manifests'")
        self.assertProblem({"id": "s", "kind": "sequence", "question": "q", "alt": "a"},
                           "needs 'mermaid'")
        self.assertProblem({"id": "s", "kind": "flow", "question": "q", "alt": "a"},
                           "needs 'nodes'")

    def test_cli_reports_errors_and_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            bad = self.spec(edges=[{"from": "a", "to": "ghost"}])
            del bad["alt"]
            path = write_yaml(d, "bad.yaml", bad)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = draw.main([path, "--no-render", "--out", d])
            self.assertEqual(code, 2)
            text = err.getvalue()
            self.assertIn("missing required field 'alt'", text)
            self.assertIn("unknown node 'ghost'", text)
            self.assertFalse(os.path.exists(os.path.join(d, "mini.drawio")))

    def test_examples_are_valid(self):
        for path in (ARCH, FLOW):
            icons = {n["icon"].split(":")[0] for n in draw.load_spec(path)["nodes"]}
            self.assertEqual(icons, {"box", "aws", "external"})


class GenerateTest(unittest.TestCase):
    """Generation without draw.io (--no-render)."""

    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp(prefix="draw-test-")
        for spec in (ARCH, FLOW):
            assert run_main([spec, "--no-render", "--out", cls.out]) == 0
        cls.arch = os.path.join(cls.out, "store-architecture.drawio")
        cls.flow = os.path.join(cls.out, "order-flow.drawio")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out, ignore_errors=True)

    def test_deterministic_output(self):
        for spec, stem in ((ARCH, "store-architecture"), (FLOW, "order-flow")):
            with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
                for d in (d1, d2):
                    self.assertEqual(run_main([ARCH, "--no-render", "--out", d]), 0)
                    self.assertEqual(run_main([spec, "--no-render", "--out", d]), 0)
                for suffix in (".drawio", ".layout.json"):
                    with open(os.path.join(d1, stem + suffix), "rb") as a, \
                            open(os.path.join(d2, stem + suffix), "rb") as b:
                        self.assertEqual(a.read(), b.read(), stem + suffix)
        # and re-running in place does not change the bytes either
        with open(self.arch, "rb") as f:
            before = f.read()
        run_main([ARCH, "--no-render", "--out", self.out])
        with open(self.arch, "rb") as f:
            self.assertEqual(before, f.read())

    def test_stable_ids_from_spec(self):
        c = cells(self.arch)
        for cid in ("g-backend", "g-backendk", "g-shop", "g-shopk", "n-orders", "n-table", "n-queue",
                    "n-web", "n-cart", "n-shipping", "e1-web-orders", "e5-cart-web"):
            self.assertIn(cid, c)

    def test_node_and_edge_labels_present(self):
        spec = draw.load_spec(ARCH)
        c = cells(self.arch)
        for n in spec["nodes"]:
            value = c["n-" + n["id"]].get("value")
            self.assertIn(n["label"], value.replace("<br>", " "))
            if n.get("sub"):
                self.assertIn(n["sub"], value)
        values = {c[k].get("value") for k in c if k.startswith("e")}
        for want in ("1. Places order", "2. Saves order", "3. Queues invoice",
                     "4. Requests shipment", "Watches carts"):
            self.assertIn(want, values)
        for k, cell in c.items():
            if cell.get("edge") == "1":
                self.assertTrue(cell.get("value"), f"edge {k} has an empty label")

    def test_no_empty_labels_except_markers(self):
        for path in (self.arch, self.flow):
            for k, cell in cells(path).items():
                if cell.get("vertex") != "1":
                    continue
                st = style_map(cell.get("style"))
                if {"stackCopy", "legend", "decorative"} & set(st):
                    continue
                self.assertTrue(cell.get("value"), f"{os.path.basename(path)}: {k} has no label")

    def test_account_is_yellow_box_with_title_inside_top_left(self):
        c = cells(self.arch)
        for gid, label in (("g-backend", "Order account"), ("g-shop", "Shop account")):
            st = style_map(c[gid].get("style"))
            self.assertEqual(c[gid].get("value"), label)
            self.assertNotIn("verticalLabelPosition", st)
            self.assertEqual(st["verticalAlign"], "top")
            self.assertEqual(st["align"], "left")
            self.assertEqual(st["dashed"], "0")
            self.assertNotIn("dashPattern", st)
            self.assertEqual(st["fillColor"], "#FFF2CC")
            self.assertEqual(st["strokeColor"], "#D6B656")
            self.assertEqual(st["fontColor"], "#232F3E")
            self.assertEqual(st["strokeWidth"], "1.5")
            self.assertEqual(st["container"], "1")

    def test_nested_boundaries_alternate_yellow_shades(self):
        spec = {
            "id": "nest", "kind": "architecture", "question": "q", "alt": "a",
            "groups": [{"id": "outer", "type": "generic", "label": "Outer"},
                       {"id": "acct", "type": "account", "parent": "outer", "label": "Account"},
                       {"id": "eks", "type": "eks-cluster", "parent": "acct", "label": "Cluster"},
                       {"id": "ns", "type": "namespace", "parent": "eks", "label": "ns"},
                       {"id": "solo", "type": "account", "label": "Solo"}],
            "nodes": [{"id": "a", "icon": "box", "group": "ns", "label": "A"},
                      {"id": "b", "icon": "box", "group": "solo", "label": "B"}],
            "edges": [{"from": "a", "to": "b", "label": "Calls"}],
        }
        with tempfile.TemporaryDirectory() as d:
            path = write_yaml(d, "nest.yaml", spec)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            c = cells(os.path.join(d, "nest.drawio"))
            fill = {g: style_map(c["g-" + g].get("style"))["fillColor"] for g in ("outer", "acct", "ns", "solo")}
            # generic, account, namespace alternate; the EKS cluster in between stays unfilled
            self.assertEqual(fill, {"outer": "#FFF2CC", "acct": "#FFE699", "ns": "#FFF2CC", "solo": "#FFF2CC"})
            self.assertEqual(style_map(c["g-eks"].get("style"))["fillColor"], "none")
            for g in ("outer", "acct", "ns"):
                st = style_map(c["g-" + g].get("style"))
                self.assertEqual(st["strokeColor"], "#D6B656")
                self.assertEqual(st["dashed"], "0")
            # containment: children are parented to their group cell, which follows its parent
            order = list(c)
            for child, parent in (("g-acct", "g-outer"), ("g-eks", "g-acct"), ("g-ns", "g-eks"), ("n-a", "g-ns")):
                self.assertEqual(c[child].get("parent"), parent)
                self.assertLess(order.index(parent), order.index(child))

    def test_eks_cluster_has_badge_and_label(self):
        c = cells(self.arch)
        st = style_map(c["g-backendk"].get("style"))
        self.assertEqual(st["strokeColor"], "#ED7100")
        self.assertEqual(c["g-backendk"].get("value"), "Order cluster")
        badge = c["g-backendk-icon"]
        bst = style_map(badge.get("style"))
        self.assertEqual(badge.get("parent"), "g-backendk")
        self.assertEqual(bst["resIcon"], "mxgraph.aws4.eks")
        self.assertEqual(bst["decorative"], "1")
        geo = badge.find("mxGeometry")
        self.assertEqual((geo.get("width"), geo.get("height")), ("24", "24"))

    def test_helvetica_in_every_style(self):
        for path in (self.arch, self.flow):
            for k, cell in cells(path).items():
                if cell.get("style") is not None:
                    self.assertIn("fontFamily=Helvetica", cell.get("style"), k)

    def test_edge_styles(self):
        c = cells(self.arch)
        for k, cell in c.items():
            if cell.get("edge") != "1":
                continue
            st = style_map(cell.get("style"))
            self.assertEqual(st["edgeStyle"], "orthogonalEdgeStyle")
            self.assertEqual(st["strokeColor"], "#232F3E")
            self.assertEqual(st["labelBackgroundColor"], "#FFFFFF")
            self.assertEqual(st["fontSize"], "11")
        self.assertEqual(style_map(c["e5-cart-web"].get("style")).get("dashed"), "1")
        self.assertNotIn("dashed", style_map(c["e1-web-orders"].get("style")))

    def test_children_use_parent_relative_coordinates(self):
        c = cells(self.arch)
        self.assertEqual(c["n-orders"].get("parent"), "g-backendk")
        self.assertEqual(c["g-backendk"].get("parent"), "g-backend")
        lay = load_json(os.path.join(self.out, "store-architecture.layout.json"))
        backend_x = float(c["g-backend"].find("mxGeometry").get("x"))
        backendk_rel_x = float(c["g-backendk"].find("mxGeometry").get("x"))
        self.assertAlmostEqual(backend_x + backendk_rel_x, lay["groups"]["backendk"][0], delta=1)

    def test_routes_are_orthogonal(self):
        c = cells(self.arch)
        geo = {k: v.find("mxGeometry") for k, v in c.items()}

        def absolute(cid):
            x, y = float(geo[cid].get("x")), float(geo[cid].get("y"))
            p = c[cid].get("parent")
            while p not in ("0", "1"):
                x += float(geo[p].get("x"))
                y += float(geo[p].get("y"))
                p = c[p].get("parent")
            return x, y, float(geo[cid].get("width")), float(geo[cid].get("height"))

        for k, cell in c.items():
            if cell.get("edge") != "1":
                continue
            st = style_map(cell.get("style"))
            sx, sy, sw, sh = absolute(cell.get("source"))
            tx, ty, tw, th = absolute(cell.get("target"))
            start = (sx + sw * float(st["exitX"]) + float(st.get("exitDx", 0)),
                     sy + sh * float(st["exitY"]) + float(st.get("exitDy", 0)))
            end = (tx + tw * float(st["entryX"]) + float(st.get("entryDx", 0)),
                   ty + th * float(st["entryY"]) + float(st.get("entryDy", 0)))
            pts = [(float(p.get("x")), float(p.get("y"))) for p in cell.iter("mxPoint")]
            path = [start] + pts + [end]
            for a, b in zip(path, path[1:]):
                self.assertTrue(abs(a[0] - b[0]) < 1.01 or abs(a[1] - b[1]) < 1.01,
                                f"{k}: diagonal segment {a} -> {b}")

    def test_labels_do_not_overlap_nodes_or_each_other(self):
        for stem in ("store-architecture", "order-flow"):
            lay = load_json(os.path.join(self.out, stem + ".layout.json"))
            labels = list(lay["labels"].items())
            for key, lb in labels:
                for nid, nb in lay["nodes"].items():
                    self.assertFalse(draw._overlap(lb, nb), f"{stem}: label {key} overlaps node {nid}")
            for i, (k1, a) in enumerate(labels):
                for k2, b in labels[i + 1:]:
                    self.assertFalse(draw._overlap(a, b), f"{stem}: labels {k1} and {k2} overlap")

    def test_legend_only_with_both_line_styles(self):
        c = cells(self.arch)
        self.assertIn("legend", c)
        self.assertEqual(style_map(c["legend"].get("style")).get("legend"), "1")
        self.assertEqual({c["legend-1"].get("value"), c["legend-2"].get("value")},
                         {"Data or call", "Watch or notify"})
        with tempfile.TemporaryDirectory() as d:
            path = write_yaml(d, "mini.yaml", MINIMAL)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            self.assertNotIn("legend", cells(os.path.join(d, "mini.drawio")))
            mixed = json.loads(json.dumps(MINIMAL))
            mixed["edges"].append({"from": "b", "to": "a", "label": "Notifies", "style": "dashed"})
            mixed["legend"] = "none"
            path = write_yaml(d, "mini.yaml", mixed)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            self.assertNotIn("legend", cells(os.path.join(d, "mini.drawio")))

    def test_stack_copies(self):
        c = cells(self.flow)
        copies = [k for k in c if k.startswith("n-packers-stack-")]
        self.assertEqual(sorted(copies), ["n-packers-stack-1", "n-packers-stack-2"])
        for k in copies:
            self.assertEqual(style_map(c[k].get("style")).get("stackCopy"), "1")
        keys = list(c)
        self.assertLess(keys.index("n-packers-stack-1"), keys.index("n-packers"), "copies sit behind")

    def test_manifest(self):
        with open(os.path.join(self.out, "diagrams.json")) as f:
            entries = {e["id"]: e for e in json.load(f)["diagrams"]}
        self.assertEqual(set(entries), {"store-architecture", "order-flow"})
        e = entries["order-flow"]
        self.assertEqual(e["kind"], "flow")
        self.assertEqual(e["drawio"], "order-flow.drawio")
        self.assertEqual(e["caption"], "An order from checkout to packing.")
        for key in ("id", "kind", "drawio", "png", "preview", "alt", "caption", "question"):
            self.assertIn(key, e)


class BasePinningTest(unittest.TestCase):
    def centers(self, path):
        lay = load_json(path)
        return {k: (b[0] + b[2] / 2.0, b[1] + b[3] / 2.0) for k, b in lay["nodes"].items()}

    def check_pinned(self, d):
        base = self.centers(os.path.join(d, "store-architecture.layout.json"))
        flow = self.centers(os.path.join(d, "order-flow.layout.json"))
        shared = {"orders", "table", "web", "cart", "shipping"}
        self.assertTrue(shared <= set(flow))
        for nid in shared:
            self.assertAlmostEqual(base[nid][0], flow[nid][0], delta=1, msg=nid)
            self.assertAlmostEqual(base[nid][1], flow[nid][1], delta=1, msg=nid)
        # The new node does not overlap any pinned node.
        lay = load_json(os.path.join(d, "order-flow.layout.json"))
        for nid in shared:
            self.assertFalse(draw._overlap(lay["nodes"]["packers"], lay["nodes"][nid]), nid)
        # Pinned groups keep at least their base box.
        base_lay = load_json(os.path.join(d, "store-architecture.layout.json"))
        bx, by, bw, bh = base_lay["groups"]["backend"]
        fx, fy, fw, fh = lay["groups"]["backend"]
        self.assertLessEqual(fx, bx + 1)
        self.assertLessEqual(fy, by + 1)
        self.assertGreaterEqual(fx + fw, bx + bw - 1)
        self.assertGreaterEqual(fy + fh, by + bh - 1)

    def test_flow_pins_to_rendered_base(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main([ARCH, "--no-render", "--out", d]), 0)
            self.assertEqual(run_main([FLOW, "--no-render", "--out", d]), 0)
            self.check_pinned(d)

    def test_flow_pins_without_base_layout_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main([FLOW, "--no-render", "--out", d]), 0)
            self.assertFalse(os.path.exists(os.path.join(d, "store-architecture.layout.json")))
            self.assertEqual(run_main([ARCH, "--no-render", "--out", d]), 0)
            self.check_pinned(d)

    def test_stale_base_layout_is_recomputed(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main([ARCH, "--no-render", "--out", d]), 0)
            path = os.path.join(d, "store-architecture.layout.json")
            lay = load_json(path)
            lay["spec_sha256"] = "stale"
            lay["nodes"]["orders"] = [9999, 9999, 10, 10]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(lay, f)
            self.assertEqual(run_main([FLOW, "--no-render", "--out", d]), 0)
            flow = self.centers(os.path.join(d, "order-flow.layout.json"))
            self.assertLess(flow["orders"][0], 5000)

    def test_moved_node_is_not_pinned(self):
        with tempfile.TemporaryDirectory() as d:
            import yaml
            with open(FLOW, encoding="utf-8") as f:
                spec = yaml.safe_load(f)
            spec["base"] = ARCH
            spec["id"] = "moved"
            for n in spec["nodes"]:
                if n["id"] == "shipping":
                    n["group"] = "backend"
            path = write_yaml(d, "moved.yaml", spec)
            self.assertEqual(run_main([ARCH, "--no-render", "--out", d]), 0)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            lay = load_json(os.path.join(d, "moved.layout.json"))
            backend = lay["groups"]["backend"]
            sx, sy, sw, sh = lay["nodes"]["shipping"]
            self.assertTrue(backend[0] <= sx and sx + sw <= backend[0] + backend[2], "shipping inside backend")


class LayoutUnitTest(unittest.TestCase):
    def test_back_edges_follow_spec_order(self):
        spec = {"edges": [{"from": "a", "to": "b"}, {"from": "b", "to": "c"}, {"from": "c", "to": "a"},
                          {"from": "b", "to": "a"}]}
        self.assertEqual(draw.back_edges(spec), {2, 3})

    def test_text_width_and_wrap(self):
        self.assertGreater(draw.text_width("Order service", 12, True),
                           draw.text_width("Order service", 12, False))
        self.assertEqual(draw.wrap("Handler function with a long name", 132, 12, True),
                         ["Handler function with", "a long name"])

    def test_edge_label_format(self):
        self.assertEqual(draw.edge_label({"step": "1", "label": "Places order"}), "1. Places order")
        self.assertEqual(draw.edge_label({"step": "1'", "label": "Retries"}), "1'. Retries")
        self.assertEqual(draw.edge_label({"label": "Watches"}), "Watches")

    def test_top_bottom_and_all_group_types(self):
        spec = {
            "id": "tb", "kind": "architecture", "question": "q", "alt": "a", "direction": "TB",
            "groups": [{"id": "acct", "type": "aws-account", "label": "Account"},
                       {"id": "reg", "type": "region", "parent": "acct", "label": "Region"},
                       {"id": "vpc", "type": "vpc", "parent": "reg", "label": "VPC"},
                       {"id": "sub", "type": "subnet", "parent": "vpc", "label": "Subnet"},
                       {"id": "ns", "type": "namespace", "label": "ns"},
                       {"id": "c", "type": "cell", "label": "Cell", "stack": 3}],
            "nodes": [{"id": "u", "icon": "actor", "label": "User"},
                      {"id": "api", "icon": "aws:api_gateway", "group": "sub", "label": "API"},
                      {"id": "dep", "icon": "k8s:deploy", "group": "ns", "label": "controller"},
                      {"id": "w", "icon": "box", "group": "c", "label": "Worker", "sub": "StatefulSet"}],
            "edges": [{"from": "u", "to": "api", "step": "1", "label": "Calls"},
                      {"from": "dep", "to": "w", "label": "Assigns", "both": True},
                      {"from": "api", "to": "dep"}],
        }
        with tempfile.TemporaryDirectory() as d:
            path = write_yaml(d, "tb.yaml", spec)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            c = cells(os.path.join(d, "tb.drawio"))
            self.assertIn("grIcon=mxgraph.aws4.group_region", c["g-reg"].get("style"))
            self.assertIn("grIcon=mxgraph.aws4.group_vpc2", c["g-vpc"].get("style"))
            self.assertIn("grIcon=mxgraph.aws4.group_account", c["g-acct"].get("style"))
            self.assertIn("prIcon=deploy", c["n-dep"].get("style"))
            self.assertIn("shape=umlActor", c["n-u"].get("style"))
            self.assertIn("startArrow=block", c["e2-dep-w"].get("style"))
            self.assertEqual(len([k for k in c if k.startswith("g-c-stack-")]), 2)


DRAWIO = draw.drawio_bin()


@unittest.skipUnless(DRAWIO, "draw.io desktop CLI not installed")
class RenderTest(unittest.TestCase):
    def test_render_png_and_preview(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main([ARCH, "--out", d]), 0)
            png = os.path.join(d, "store-architecture.png")
            self.assertGreater(os.path.getsize(png), 1000)
            with open(png, "rb") as f:
                data = f.read()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(b"mxfile" in data or b"zTXt" in data or b"tEXt" in data,
                            "diagram XML embedded")
            if shutil.which("sips"):
                preview = os.path.join(d, "store-architecture.preview.png")
                out = subprocess.run(["sips", "-g", "pixelWidth", preview], capture_output=True, text=True)
                self.assertIn("pixelWidth: 800", out.stdout)
            entry = load_json(os.path.join(d, "diagrams.json"))["diagrams"][0]
            self.assertEqual(entry["png"], "store-architecture.png")

    def test_sequence_from_mermaid(self):
        spec = {"id": "seq", "kind": "sequence", "question": "q", "alt": "a",
                "mermaid": "sequenceDiagram\n  participant A as Shop\n  participant C as Orders\n"
                           "  A->>C: Place order\n  C-->>A: Order placed\n"}
        with tempfile.TemporaryDirectory() as d:
            path = write_yaml(d, "seq.yaml", spec)
            self.assertEqual(run_main([path, "--out", d]), 0)
            text = read_text(os.path.join(d, "seq.drawio"))
            self.assertIn('<diagram id="seq"', text)
            self.assertIn("Place order", text)
            self.assertNotIn("Trebuchet", text)
            self.assertGreater(os.path.getsize(os.path.join(d, "seq.png")), 1000)

    def test_bad_mermaid_fails_clearly(self):
        spec = {"id": "bad", "kind": "state", "question": "q", "alt": "a", "mermaid": "not mermaid --> !!"}
        with tempfile.TemporaryDirectory() as d:
            path = write_yaml(d, "bad.yaml", spec)
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    draw.main([path, "--out", d])
            self.assertIn("could not convert the Mermaid source", str(cm.exception.code))
            self.assertFalse(os.path.exists(os.path.join(d, "bad.drawio")))


@unittest.skipUnless(draw.kube_diagrams_bin(), "kube-diagrams not installed")
class KubeDiagramsTest(unittest.TestCase):
    def test_k8s_topology_drawio(self):
        manifest = ("apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: web, namespace: demo}\n"
                    "spec:\n  selector: {matchLabels: {app: web}}\n  template:\n"
                    "    metadata: {labels: {app: web}}\n    spec: {containers: [{name: web, image: nginx}]}\n")
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "web.yaml"), "w") as f:
                f.write(manifest)
            spec = {"id": "web", "kind": "k8s-topology", "question": "q", "alt": "a", "manifests": ["web.yaml"]}
            path = write_yaml(d, "k.yaml", spec)
            self.assertEqual(run_main([path, "--no-render", "--out", d]), 0)
            text = read_text(os.path.join(d, "web.drawio"))
            self.assertIn("mxGraphModel", text)
            self.assertIn("web", text)


LINT = os.path.join(HERE, "lint_drawio.py")


class EmptyGroupTest(unittest.TestCase):
    def test_empty_groups_get_a_box(self):
        spec = dict(MINIMAL, groups=[{"id": "planned", "type": "account", "label": "Planned"},
                                     {"id": "inner", "type": "generic", "label": "Inner", "parent": "planned"},
                                     {"id": "later", "type": "account", "label": "Later"}])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main([write_yaml(d, "s.yaml", spec), "--no-render", "--out", d]), 0)
            groups = load_json(os.path.join(d, "mini.layout.json"))["groups"]
        self.assertEqual(set(groups), {"planned", "inner", "later"})
        for x, y, w, h in groups.values():
            self.assertTrue(w > 0 and h > 0)


@unittest.skipUnless(os.path.isfile(LINT), "lint_drawio.py not present")
class LintIntegrationTest(unittest.TestCase):
    def test_examples_pass_lint(self):
        with tempfile.TemporaryDirectory() as d:
            for spec, kind, stem in ((ARCH, "architecture", "store-architecture"),
                                     (FLOW, "flow", "order-flow")):
                self.assertEqual(run_main([spec, "--no-render", "--out", d]), 0)
                res = subprocess.run([sys.executable, "-I", LINT, os.path.join(d, stem + ".drawio"),
                                      "--kind", kind, "--json"], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                self.assertEqual(json.loads(res.stdout), [], res.stdout)


if __name__ == "__main__":
    unittest.main()
