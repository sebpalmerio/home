"""Tests for lint_drawio.py. Run from this directory: python3 -I -m unittest"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import zlib
from xml.sax.saxutils import quoteattr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lint_drawio  # noqa: E402

H = "fontFamily=Helvetica;"
BOX = "rounded=1;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#232F3E;fontSize=12;fontStyle=1;" + H
TEXT = "text;html=1;align=left;verticalAlign=middle;fontSize=11;" + H
ACCOUNT = ("rounded=0;whiteSpace=wrap;html=1;fillColor=#FFF2CC;strokeColor=#D6B656;strokeWidth=1.5;"
           "container=1;verticalAlign=top;align=left;fontSize=12;fontStyle=1;" + H)
CLUSTER = ("rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#ED7100;container=1;"
           "verticalAlign=top;align=left;spacingLeft=30;fontSize=12;" + H)
LEGEND = "rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#999999;container=1;legend=1;" + H
ACTOR = "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;" + H
EDGE = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor=#232F3E;"
        "fontSize=11;labelBackgroundColor=#FFFFFF;" + H)
DASHED = EDGE + "dashed=1;"
STRAIGHT = "html=1;endArrow=block;strokeColor=#232F3E;fontSize=11;" + H


def aws(name, fill="#ED7100"):
    return ("outlineConnect=0;fontColor=#232F3E;fillColor=" + fill + ";strokeColor=#ffffff;dashed=0;"
            "verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;whiteSpace=wrap;fontSize=12;"
            "fontStyle=1;aspect=fixed;shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4." + name + ";" + H)


K8S = ("aspect=fixed;html=1;dashed=0;whiteSpace=wrap;verticalLabelPosition=bottom;verticalAlign=top;"
       "fillColor=#2875E2;strokeColor=#ffffff;shape=mxgraph.kubernetes.icon2;prIcon=deploy;" + H)


def v(cid, label, x, y, w=140, h=60, style=BOX, parent="1"):
    return (f'<mxCell id="{cid}" value={quoteattr(label)} style={quoteattr(style)} vertex="1" '
            f'parent="{parent}"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def e(cid, src, tgt, label="", style=EDGE, parent="1", points=(), geo=True, sp=None, tp=None):
    attrs = f'id="{cid}" value={quoteattr(label)} style={quoteattr(style)} edge="1" parent="{parent}"'
    if src is not None:
        attrs += f' source="{src}"'
    if tgt is not None:
        attrs += f' target="{tgt}"'
    if not geo:
        return f"<mxCell {attrs}/>"
    inner = ""
    if sp:
        inner += f'<mxPoint x="{sp[0]}" y="{sp[1]}" as="sourcePoint"/>'
    if tp:
        inner += f'<mxPoint x="{tp[0]}" y="{tp[1]}" as="targetPoint"/>'
    if points:
        inner += "<Array as=\"points\">" + "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in points) + "</Array>"
    return f'<mxCell {attrs}><mxGeometry relative="1" as="geometry">{inner}</mxGeometry></mxCell>'


def model(*cells):
    return ('<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            + "".join(cells) + "</root></mxGraphModel>")


def mxfile(*cells, compressed=False):
    m = model(*cells)
    if compressed:
        co = zlib.compressobj(9, zlib.DEFLATED, -15)
        raw = co.compress(urllib.parse.quote(m, safe="").encode()) + co.flush()
        body = base64.b64encode(raw).decode()
    else:
        body = m
    return f'<mxfile host="test"><diagram id="d1" name="Page-1">{body}</diagram></mxfile>'


# A clean architecture diagram in the house style: nothing should fire.
CLEAN = [
    v("backend", "Order account", 40, 40, 520, 300, ACCOUNT),
    v("backendk", "Order cluster", 20, 40, 260, 200, CLUSTER, parent="backend"),
    v("eksicon", "", 4, 4, 24, 24, aws("eks"), parent="backendk"),
    v("orders", "Order service<br>Deployment", 60, 80, parent="backendk"),
    v("table", "Order table", 380, 110, 48, 48, aws("dynamodb"), parent="backend"),
    v("shop", "Shop account", 40, 400, 520, 200, ACCOUNT),
    v("web", "Web store", 60, 70, parent="shop"),
    v("user", "Operator", 640, 430, 30, 60, ACTOR),
    e("e1", "web", "orders", "1. Places order"),
    e("e2", "orders", "table", "2. Saves order"),
    e("e3", "user", "web", "Watches status", DASHED),
    v("legend", "", 640, 40, 170, 60, LEGEND),
    v("lg1", "Solid: call or data", 10, 5, 150, 20, TEXT, parent="legend"),
    v("lg2", "Dashed: watch or notify", 10, 30, 150, 20, TEXT, parent="legend"),
    e("lge1", None, None, "", EDGE, parent="legend", sp=(0, 0), tp=(8, 0)),
]
CLEAN_DOC = """# Ordering

The Order account runs the Order cluster with the Order service and holds the
order   table. The Shop account runs the Web store. An Operator watches.

1. The store places an order.
2. The service saves it.
"""


class Base(unittest.TestCase):
    def lint(self, *cells, kind="architecture", doc=None, compressed=False, raw=None):
        fd, path = tempfile.mkstemp(suffix=".drawio")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(raw if raw is not None else mxfile(*cells, compressed=compressed))
        self.addCleanup(os.unlink, path)
        return lint_drawio.lint_file(path, kind, doc)

    @staticmethod
    def ids(findings):
        return {(f["tier"], f["id"]) for f in findings}

    def assertFires(self, findings, tier, cid):
        self.assertIn((tier, cid), self.ids(findings), findings)

    def assertQuiet(self, findings, cid):
        self.assertNotIn(cid, {f["id"] for f in findings}, findings)


class CleanTest(Base):
    def test_clean_diagram_has_no_findings(self):
        self.assertEqual(self.lint(*CLEAN, doc=CLEAN_DOC), [])

    def test_compressed_clean_diagram_has_no_findings(self):
        self.assertEqual(self.lint(*CLEAN, doc=CLEAN_DOC, compressed=True), [])

    def test_compressed_diagram_is_decoded(self):
        f = self.lint(*CLEAN, v("ph", "Text", 640, 200), compressed=True)
        self.assertFires(f, 1, "X1")

    def test_bare_graph_model_root(self):
        self.assertEqual(self.lint(raw=model(*CLEAN), doc=CLEAN_DOC), [])


class ValidityTest(Base):
    def test_v0_unparseable(self):
        self.assertFires(self.lint(raw="<mxfile><diagram>"), 1, "V0")

    def test_v0_duplicate_id(self):
        self.assertFires(self.lint(v("a", "Alpha", 0, 0), v("a", "Again", 300, 0)), 1, "V0")

    def test_v1_unknown_target(self):
        self.assertFires(self.lint(v("a", "Alpha", 0, 0), e("x", "a", "ghost")), 1, "V1")

    def test_v1_missing_target(self):
        f = self.lint(v("a", "Alpha", 0, 0), e("x", "a", None, tp=(400, 30)))
        self.assertFires(f, 1, "V1")

    def test_v1_missing_endpoint_is_warning_in_sequence(self):
        f = self.lint(v("a", "Alpha", 0, 0), e("x", "a", None, tp=(400, 30)), kind="sequence")
        self.assertFires(f, 3, "V1")
        self.assertNotIn((1, "V1"), self.ids(f))

    def test_v1_edge_without_geometry(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 300, 0), e("x", "a", "b", geo=False))
        self.assertFires(f, 1, "V1")

    def test_v1_quiet_for_connected_edges(self):
        self.assertQuiet(self.lint(*CLEAN), "V1")

    def test_v2_child_outside_parent(self):
        f = self.lint(v("g", "Group", 0, 0, 200, 100, ACCOUNT), v("c", "Child", 120, 20, parent="g"))
        self.assertFires(f, 2, "V2")

    def test_v2_child_inside_parent(self):
        f = self.lint(v("g", "Group", 0, 0, 200, 100, ACCOUNT), v("c", "Child", 20, 20, parent="g"))
        self.assertQuiet(f, "V2")

    def test_v3_unknown_resicon(self):
        f = self.lint(v("k", "Cluster", 0, 0, 48, 48, aws("elastic_kubernetes_service")))
        self.assertFires(f, 1, "V3")

    def test_v3_known_resicon(self):
        self.assertQuiet(self.lint(v("k", "Cluster", 0, 0, 48, 48, aws("eks"))), "V3")


class GeometryTest(Base):
    def test_g1_sibling_overlap(self):
        self.assertFires(self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 100, 30)), 1, "G1")

    def test_g1_ignores_container_child_stack_and_text(self):
        f = self.lint(
            v("g", "Group", 0, 0, 300, 200, ACCOUNT),
            v("c", "Child", 20, 40, parent="g"),
            v("s1", "", 8, 8, 300, 200, ACCOUNT.replace("container=1;", "") + "stackCopy=1;"),
            v("t", "Note", 30, 50, 80, 20, TEXT),
        )
        self.assertQuiet(f, "G1")

    def test_g1_shape_straddling_unrelated_container(self):
        f = self.lint(v("g", "Group", 0, 0, 300, 200, ACCOUNT), v("b", "Beta", 250, 50))
        self.assertFires(f, 1, "G1")

    def test_g1_legend_overlapping_shape(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("lg", "", 100, 30, 150, 60, LEGEND),
                      v("lt", "Solid: call", 5, 5, 140, 20, TEXT, parent="lg"))
        self.assertFires(f, 1, "G1")

    def test_g1_is_warning_in_sequence(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 100, 30), kind="sequence")
        self.assertFires(f, 3, "G1")

    def test_g2_straight_edge_through_shape(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 250, 0), v("c", "Gamma", 500, 0),
                      e("x", "a", "c", "", STRAIGHT))
        self.assertFires(f, 1, "G2")

    def test_g2_waypoints_route_around(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 250, 0), v("c", "Gamma", 500, 0),
                      e("x", "a", "c", "", EDGE, points=[(70, 120), (570, 120)]))
        self.assertQuiet(f, "G2")

    def test_g2_ambiguous_orthogonal_route_is_not_flagged(self):
        # only one of the possible elbow routes would cross b
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 250, 0), v("c", "Gamma", 500, 200),
                      e("x", "a", "c"))
        self.assertQuiet(f, "G2")

    def test_g2_ignores_endpoint_containers(self):
        f = self.lint(v("g", "Group", 200, 0, 400, 200, ACCOUNT), v("in", "Inner", 20, 70, parent="g"),
                      v("a", "Alpha", 0, 70), e("x", "a", "in", "", STRAIGHT))
        self.assertQuiet(f, "G2")

    def _crossing(self, n):
        cells = [v("l", "Left", 0, 300, 60, 40), v("r", "Right", 1000, 300, 60, 40),
                 e("h", "l", "r", "", STRAIGHT)]
        for i in range(n):
            x = 150 + i * 200
            cells += [v(f"t{i}", f"Top {i}", x, 0, 60, 40), v(f"b{i}", f"Bottom {i}", x, 600, 60, 40),
                      e(f"v{i}", f"t{i}", f"b{i}", "", STRAIGHT)]
        return self.lint(*cells)

    def test_g3_more_than_three_crossings(self):
        self.assertFires(self._crossing(4), 2, "G3")

    def test_g3_three_crossings_ok(self):
        self.assertQuiet(self._crossing(3), "G3")

    def test_g4_too_wide(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 1700, 800))
        self.assertFires(f, 2, "G4")

    def test_g4_aspect(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 900, 0))
        self.assertFires(f, 2, "G4")

    def test_g4_ok(self):
        self.assertQuiet(self.lint(*CLEAN), "G4")


class TextTest(Base):
    def test_x1_placeholder(self):
        self.assertFires(self.lint(v("a", "Text", 0, 0)), 1, "X1")

    def test_x1_placeholder_edge_label(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 300, 0), e("x", "a", "b", "Label"))
        self.assertFires(f, 1, "X1")

    def test_x1_empty_box(self):
        self.assertFires(self.lint(v("a", "", 0, 0)), 1, "X1")

    def test_x1_empty_container_and_stack_copy_ok(self):
        f = self.lint(v("g", "", 0, 0, 300, 200, ACCOUNT), v("c", "Child", 20, 40, parent="g"),
                      v("s", "", 400, 0, 140, 60, BOX + "stackCopy=1;"))
        self.assertQuiet(f, "X1")

    def test_x2_icon_without_label(self):
        self.assertFires(self.lint(v("q", "", 0, 0, 48, 48, aws("sqs", "#E7157B"))), 1, "X2")

    def test_x2_k8s_icon_without_label(self):
        self.assertFires(self.lint(v("d", "", 0, 0, 48, 48, K8S)), 1, "X2")

    def test_x2_decorative_icon_ok(self):
        f = self.lint(v("cl", "Cluster", 0, 0, 300, 200, CLUSTER),
                      v("i", "", 4, 4, 24, 24, aws("eks"), parent="cl"),
                      v("w", "Worker", 60, 60, parent="cl"))
        self.assertQuiet(f, "X2")
        self.assertQuiet(f, "X1")

    def test_x3_label_too_long(self):
        f = self.lint(v("a", "A very long component name that cannot fit", 0, 0, 120, 40))
        self.assertFires(f, 2, "X3")

    def test_x3_unwrapped_label_too_wide(self):
        f = self.lint(v("a", "Reconciliation controller", 0, 0, 100, 60, BOX.replace("whiteSpace=wrap;", "")))
        self.assertFires(f, 2, "X3")

    def test_x3_fits(self):
        self.assertQuiet(self.lint(v("a", "Short name", 0, 0, 140, 60)), "X3")


class ColorTest(Base):
    def test_c1_dashed_and_solid_without_legend(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 300, 0), v("c", "Gamma", 300, 200),
                      e("x", "a", "b"), e("y", "a", "c", "", DASHED))
        self.assertFires(f, 2, "C1")

    def test_c1_watch_or_notify_text_counts_as_legend(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 300, 0), v("c", "Gamma", 300, 200),
                      e("x", "a", "b"), e("y", "a", "c", "", DASHED),
                      v("k", "Dashed: watch or notify", 0, 300, 160, 20, TEXT))
        self.assertQuiet(f, "C1")

    def test_c1_single_style_ok(self):
        f = self.lint(v("a", "Alpha", 0, 0), v("b", "Beta", 300, 0), e("x", "a", "b"))
        self.assertQuiet(f, "C1")

    def test_c2_status_fill(self):
        f = self.lint(v("a", "Alpha", 0, 0, style=BOX.replace("#FFFFFF", "#f5f5f5")))
        self.assertFires(f, 2, "C2")

    def test_c2_too_many_colors(self):
        colors = ["#FF0000", "#00FF00", "#0000FF", "#FFAA00", "#AA00FF", "#00AAFF", "#AAFF00"]
        cells = [v(f"n{i}", f"Node {i}", i * 160, 0,
                   style=BOX.replace("strokeColor=#232F3E", "strokeColor=" + c)) for i, c in enumerate(colors)]
        f = self.lint(*cells)
        self.assertTrue(any(x["id"] == "C2" and "meaningful" in x["message"] for x in f), f)

    def test_c2_yellow_boundaries_ok(self):
        nested = ACCOUNT.replace("#FFF2CC", "#FFE699")
        f = self.lint(v("g", "Outer", 0, 0, 600, 400, ACCOUNT),
                      v("h", "Inner", 20, 40, 400, 300, nested, parent="g"),
                      v("c", "Child", 20, 40, parent="h"))
        self.assertQuiet(f, "C2")

    def test_c2_aws_icon_fills_ok(self):
        f = self.lint(v("q", "Queue", 0, 0, 48, 48, aws("sqs", "#E7157B")),
                      v("t", "Table", 200, 0, 48, 48, aws("dynamodb", "#C925D1")))
        self.assertQuiet(f, "C2")


def nodes(n, cols=6):
    return [v(f"n{i}", f"Node {i}", (i % cols) * 170, (i // cols) * 100) for i in range(n)]


class ComplexityTest(Base):
    def test_k1_flow_over_ten_fails(self):
        self.assertFires(self.lint(*nodes(11), kind="flow"), 1, "K1")

    def test_k1_flow_ten_ok(self):
        self.assertQuiet(self.lint(*nodes(10), kind="flow"), "K1")

    def test_k1_architecture_warn_and_fail(self):
        self.assertFires(self.lint(*nodes(21)), 2, "K1")
        self.assertFires(self.lint(*nodes(31)), 1, "K1")
        self.assertQuiet(self.lint(*nodes(20)), "K1")

    def test_k1_k8s_topology_warns(self):
        f = self.lint(*nodes(31), kind="k8s-topology")
        self.assertFires(f, 2, "K1")
        self.assertNotIn((1, "K1"), self.ids(f))

    def test_k1_ignores_containers_text_legend_and_stack_copies(self):
        extra = [v("g", "Group", 0, 1000, 300, 200, ACCOUNT), v("c", "Child", 20, 40, parent="g"),
                 v("t", "Note", 400, 1000, 80, 20, TEXT),
                 v("s", "", 600, 1000, 140, 60, BOX + "stackCopy=1;"),
                 v("lg", "Legend", 800, 1000, 150, 60, LEGEND),
                 v("lt", "Solid: call", 5, 5, 140, 20, TEXT, parent="lg")]
        self.assertQuiet(self.lint(*nodes(9), *extra, kind="flow"), "K1")

    def _nest(self, depth):
        cells, parent = [], "1"
        for i in range(depth - 1):
            cells.append(v(f"g{i}", f"Level {i}", 10, 30, 600 - i * 100, 500 - i * 80, ACCOUNT, parent=parent))
            parent = f"g{i}"
        cells.append(v("leaf", "Leaf", 10, 30, 80, 40, parent=parent))
        return self.lint(*cells)

    def test_k2_too_deep(self):
        self.assertFires(self._nest(5), 2, "K2")

    def test_k2_four_ok(self):
        self.assertQuiet(self._nest(4), "K2")

    def test_k3_mixed_aws_sets(self):
        f = self.lint(v("a", "Old", 0, 0, 48, 48, "shape=mxgraph.aws3.lambda;" + H),
                      v("b", "New", 200, 0, 48, 48, aws("lambda")))
        self.assertFires(f, 2, "K3")
        self.assertTrue(any("mixed" in x["message"] for x in f if x["id"] == "K3"))

    def test_k3_non_allowlisted_shape(self):
        self.assertFires(self.lint(v("a", "Alpha", 0, 0, style="ellipse;whiteSpace=wrap;html=1;" + H)),
                         2, "K3")

    def test_k3_uml_shapes_ok_in_state(self):
        f = self.lint(v("a", "Running", 0, 0, style="ellipse;whiteSpace=wrap;html=1;" + H), kind="state")
        self.assertQuiet(f, "K3")

    def test_k3_images_ok_in_k8s_topology(self):
        f = self.lint(v("a", "web", 0, 0, 48, 48, "shape=image;image=data:image/png,AAAA;" + H),
                      kind="k8s-topology")
        self.assertQuiet(f, "K3")

    def test_k3_ignores_legend_samples(self):
        f = self.lint(v("lg", "", 0, 0, 170, 60, LEGEND),
                      v("l1", "Data or call", 5, 5, 160, 20, "shape=line;html=1;" + H, parent="lg"))
        self.assertQuiet(f, "K3")

    def test_k3_allowlisted(self):
        self.assertQuiet(self.lint(*CLEAN), "K3")


class FontTest(Base):
    def test_f1_missing_helvetica(self):
        f = self.lint(v("a", "Alpha", 0, 0, style="rounded=1;whiteSpace=wrap;html=1;"))
        self.assertFires(f, 2, "F1")

    def test_f1_is_warning_for_other_generators(self):
        for kind in ("sequence", "state", "k8s-topology"):
            f = self.lint(v("a", "Alpha", 0, 0, style="rounded=1;whiteSpace=wrap;html=1;"), kind=kind)
            self.assertFires(f, 3, "F1")

    def test_f1_unlabelled_cell_ok(self):
        f = self.lint(v("g", "", 0, 0, 300, 200, "container=1;fillColor=none;"),
                      v("c", "Child", 20, 40, parent="g"))
        self.assertQuiet(f, "F1")


class SpecDocTest(Base):
    def test_s1_label_missing_from_doc(self):
        f = self.lint(*CLEAN, doc=CLEAN_DOC.replace("Web store", "web daemon"))
        self.assertFires(f, 1, "S1")

    def test_s1_case_and_whitespace_insensitive(self):
        doc = CLEAN_DOC.replace("Order service", "order\n   SERVICE")
        self.assertQuiet(self.lint(*CLEAN, doc=doc), "S1")

    def test_s1_strips_markdown_emphasis(self):
        doc = CLEAN_DOC.replace("Order service", "**Order** `service`")
        self.assertQuiet(self.lint(*CLEAN, doc=doc), "S1")

    def test_s1_skipped_without_doc(self):
        self.assertQuiet(self.lint(v("a", "Unmentioned", 0, 0)), "S1")

    def _steps(self, *labels):
        cells = [v("a", "Alpha", 0, 0), v("b", "Beta", 0, 200)]
        cells += [e(f"x{i}", "a", "b", lab) for i, lab in enumerate(labels)]
        return cells

    def test_s2_gap(self):
        self.assertFires(self.lint(*self._steps("1. Go", "3. Stop")), 1, "S2")

    def test_s2_bad_start(self):
        self.assertFires(self.lint(*self._steps("2. Go", "3. Stop")), 1, "S2")

    def test_s2_zero_primes_ok(self):
        self.assertQuiet(self.lint(*self._steps("0. Trigger", "1. Go", "1'. Retry", "2. Stop")), "S2")

    def test_s2_curly_prime(self):
        self.assertQuiet(self.lint(*self._steps("1. Go", "1\u2019. Retry", "2. Stop")), "S2")

    def test_s2_decimal_is_not_a_step(self):
        self.assertQuiet(self.lint(*self._steps("1.5 GB per second", "3. Stop", "1. Go", "2. Then")), "S2")

    def test_s2_edge_label_child(self):
        cells = self._steps("1. Go") + [
            e("x9", "a", "b"),
            '<mxCell id="lab" value="3. Stop" style="edgeLabel;html=1;fontFamily=Helvetica;" vertex="1" '
            'connectable="0" parent="x9"><mxGeometry x="-0.1" relative="1" as="geometry"/></mxCell>']
        self.assertFires(self.lint(*cells), 1, "S2")

    def test_s3_list_mismatch(self):
        doc = "Alpha and Beta.\n\n1. Go\n2. Then\n3. Extra\n"
        self.assertFires(self.lint(*self._steps("1. Go", "2. Then"), doc=doc), 2, "S3")

    def test_s3_list_matches(self):
        doc = "Alpha and Beta.\n\n1. Go\n   more detail\n\n2. Then\n"
        self.assertQuiet(self.lint(*self._steps("0. Kick", "1. Go", "2. Then"), doc=doc), "S3")

    def test_s3_list_in_code_fence_ignored(self):
        doc = "Alpha and Beta.\n\n```\n1. Go\n2. Then\n```\n"
        self.assertFires(self.lint(*self._steps("1. Go", "2. Then"), doc=doc), 2, "S3")


class CliTest(Base):
    def run_cli(self, text, *args):
        fd, path = tempfile.mkstemp(suffix=".drawio")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        self.addCleanup(os.unlink, path)
        return subprocess.run([sys.executable, "-I", os.path.join(HERE, "lint_drawio.py"), path, *args],
                              capture_output=True, text=True), path

    def test_exit_1_on_t1_and_line_format(self):
        res, path = self.run_cli(mxfile(v("a", "Text", 0, 0)))
        self.assertEqual(res.returncode, 1)
        self.assertIn(f"{path}: [T1 X1] placeholder label 'Text' | a \"Text\"", res.stdout)

    def test_exit_0_on_t2_only(self):
        res, _ = self.run_cli(mxfile(v("a", "Alpha", 0, 0, style="rounded=1;whiteSpace=wrap;html=1;")))
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("[T2 F1]", res.stdout)

    def test_json_and_doc(self):
        fd, doc = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(CLEAN_DOC)
        self.addCleanup(os.unlink, doc)
        res, _ = self.run_cli(mxfile(*CLEAN), "--json", "--doc", doc, "--kind", "architecture")
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(json.loads(res.stdout), [])

    def test_multi_page_paths(self):
        page = model(v("a", "Text", 0, 0))
        text = (f'<mxfile><diagram id="p1" name="One">{page}</diagram>'
                f'<diagram id="p2" name="Two">{page}</diagram></mxfile>')
        res, path = self.run_cli(text, "--json")
        paths = {f["path"] for f in json.loads(res.stdout)}
        self.assertEqual(paths, {f"{path}#One", f"{path}#Two"})


if __name__ == "__main__":
    unittest.main()
