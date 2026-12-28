#!/usr/bin/env python3
"""Structural lint for /draw .drawio files (stdlib only).

usage: python3 -I lint_drawio.py FILE.drawio [--kind KIND] [--doc DOC.md] [--json]

Prints one finding per line as `<path>: [T<n> <ID>] message | element`, or a
JSON list with --json. Exit status is 1 when any T1 finding is present, else 0.
Tiers: T1 blocks, T2 must be fixed or justified, T3 is a warning.

Checks
  V0 T1  unparseable file, duplicate cell id, or dangling parent
  V1 T1  edge with a missing/unknown source or target, or no mxGeometry
  V2 T2  child vertex geometry outside its parent container
  V3 T1  unknown AWS4 resIcon name (draw.io renders an empty tile)
  G1 T1  two unrelated vertices overlap
  G2 T1  an edge path runs through a vertex that is not one of its endpoints
  G3 T2  more than 3 edge crossings
  G4 T2  aspect ratio outside 0.4-3.0, or wider than 1600px
  X1 T1  placeholder label, or empty label on a plain vertex
  X2 T1  AWS or Kubernetes icon without a label
  X3 T2  label estimated wider/taller than its box (Helvetica ~0.55em/char)
  C1 T2  dashed and solid edges but no legend
  C2 T2  non-house fill colors, or more than 6 meaningful colors (the yellow
         boundary fills and stroke are house colors and do not count)
  K1 T1/T2 node density per kind
  K2 T2  nesting deeper than 4 levels
  K3 T2  icon set or shape outside the allowlist
  F1 T2  labelled cell without fontFamily=Helvetica
  S1 T1  (--doc) vertex label missing from the doc text
  S2 T1  step numbers on edges are not contiguous from 0 or 1
  S3 T2  (--doc) no ordered list in the doc with one item per step

Kind profiles: sequence, state and k8s-topology come from other generators
(mermaid import, KubeDiagrams), so F1, C1, C2 and non-allowlisted shapes in K3
drop to T3 there; G1, G2 and edges without endpoints drop to T3 for sequence;
S1 is T2 for k8s-topology. Default kind is architecture.

Markers the linter understands in cell styles: `legend=1` (legend container or
cell; it and its descendants are skipped by most checks), `stackCopy=1`
(offset copy drawn behind a stacked group or node), `decorative=1` (icon that
deliberately has no label, such as the EKS icon in a cluster corner).
"""
import argparse
import base64
import html
import json
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

KINDS = ("architecture", "flow", "option", "k8s-topology", "sequence", "state")
OTHER_GEN = {"k8s-topology", "sequence", "state"}

AWS4_RESICONS = frozenset("""
activate all_products amplify analytics apache_mxnet_on_aws api_gateway app_config app_mesh
app_runner app_studio app_wizard appfabric appflow application_auto_scaling application_composer
application_discovery_service application_integration application_recovery_controller appsync
artifact athena audit_manager augmented_ai aurora auto_scaling2 auto_scaling3 autoscaling
b2b_data_interchange backint_agent backup batch bedrock bedrock_agentcore blockchain
bottlerocket braket budgets_2 business_application certificate_manager_3 chatbot chime chime_sdk
clean_rooms client_vpn cloud_control_api cloud_development_kit cloud_directory cloud_map
cloud_wan cloud9 cloudendure_disaster_recovery cloudendure_migration cloudformation cloudfront
cloudhsm cloudsearch2 cloudshell cloudtrail cloudwatch_2 codeartifact codebuild codecatalyst
codecommit codedeploy codeguru codeguru_2 codepipeline codewhisperer cognito
command_line_interface comprehend comprehend_medical compute compute_optimizer config connect
console_mobile_application contact_center containers control_tower corretto
cost_and_usage_report cost_explorer cost_management custom_billing_manager customer_enablement
customer_engagement data_exchange data_transfer_terminal database database_migration_service
datasync datazone deadline_cloud deep_learning_amis deep_learning_containers deepracer
desktop_and_app_streaming detective developer_tools device_farm devops_agent devops_guru
direct_connect directory_service distro_for_opentelemetry documentdb_with_mongodb_compatibility
dynamodb ec2 ec2_image_builder ecr ecs ecs_anywhere eks eks_anywhere eks_distro
elastic_beanstalk elastic_block_store elastic_fabric_adapter elastic_file_system
elastic_inference_2 elastic_load_balancing elastic_vmware_service elasticache
elasticsearch_service elemental elemental_inference elemental_link elemental_mediaconnect
elemental_mediaconvert elemental_medialive elemental_mediapackage elemental_mediastore
elemental_mediatailor emr end_user_messaging entity_resolution eventbridge express_workflow
fargate fault_injection_simulator file_cache finops_agent finspace firewall_manager forecast
fraud_detector freertos fsx fsx_for_lustre fsx_for_netapp_ontap fsx_for_openzfs
fsx_for_windows_file_server gamelift_2 gamelift_streams games general glacier global_accelerator
glue glue_databrew greengrass ground_station guardduty healthimaging healthlake healthscribe
identity_and_access_management inspector interactive_video interconnect internet_of_things
iot_core iot_device_defender iot_device_management iot_events iot_expresslink iot_fleetwise
iot_sitewise iot_twinmaker iq kendra key_management_service keyspaces kinesis
kinesis_data_firehose kinesis_data_streams kinesis_video_streams lake_formation lambda lex
license_manager lightsail lightsail_for_research local_zones location_service
lookout_for_equipment lookout_for_vision machine_learning macie mainframe_modernization
managed_apache_cassandra_service managed_blockchain managed_service_for_apache_flink
managed_service_for_grafana managed_service_for_prometheus managed_services
managed_streaming_for_kafka managed_workflows_for_apache_airflow management_and_governance
management_console marketplace media_services memorydb_for_redis migration_and_transfer
migration_evaluator mobile monitron mq multicloud_and_hybrid neptune network_firewall
networking_and_content_delivery neuron_ml_sdk nice_dcv nitro_enclaves nova2 omics
open_3d_engine_2 oracle_database_at_aws organizations outposts outposts_1u_and_2u_servers
panorama parallel_cluster parallel_computing_service partner_central payment_cryptography
personal_health_dashboard personalize pinpoint polly private_certificate_authority
professional_services proton q quantum_technologies quick_suite rds red_hat_openshift redshift
rekognition_2 repost repost_private reserved_instance_reporting resilience_hub
resource_access_manager resource_explorer route_53 rtb_fabric s3 s3_on_outposts_storage
sagemaker sagemaker_2 sagemaker_ground_truth sagemaker_studio_lab satellite savings_plans
secrets_manager security_agent security_hub security_identity_and_compliance
security_incident_response security_lake serverless serverless_application_repository
service_catalog service_management_connector shield signer simple_email_service simspace_weaver
single_sign_on site_to_site_vpn snowball snowball_edge sns sqs step_functions storage
storage_gateway supply_chain support sustainability systems_manager
systems_manager_incident_manager telco_network_builder tensorflow_on_aws textract
thinkbox_deadline thinkbox_frost thinkbox_krakatoa thinkbox_stoke thinkbox_xmesh timestream
tools_and_sdks torchserve training_certification transcribe transfer_family transform
transit_gateway translate trusted_advisor user_notifications verified_access
verified_permissions vpc vpc_lattice vpc_privatelink waf wavelength well_architect_tool wickr
workdocs workmail workspaces workspaces_thin_client xray
""".split())

PLACEHOLDERS = {"text", "label", "untitled", "untitled diagram", "textbox", "new text"}
ORTHO_STYLES = {"orthogonaledgestyle", "elbowedgestyle", "entityrelationedgestyle",
                "segmentedgestyle", "sideToSideEdgeStyle".lower(), "topToBottomEdgeStyle".lower()}
ALLOWED_PLAIN_SHAPES = {"rect", "text", "umlActor", "group", "swimlane", "label"}
UML_SHAPES = {"umlLifeline", "umlFrame", "umlDestroy", "umlActor", "ellipse", "doubleEllipse",
              "rhombus", "line", "note", "partialRectangle", "endState", "startState"}
WHITE_FILLS = {"", "none", "default", "transparent", "#ffffff", "#fff", "white", "inherit"}
# Yellow ownership boundaries (draw.io standard yellow plus the nested shade) and their stroke.
BOUNDARY_COLORS = {"#fff2cc", "#ffe699", "#d6b656"}
STEP_RE = re.compile(r"^\s*(\d+)([a-z]?)((?:'|\u2019|\u2032)*)\.(?:\s+|$)")
LIST_ITEM_RE = re.compile(r"^ {0,3}\d+[.)]\s+\S")
DENSITY = {  # kind: (warn_T2_above, fail_T1_above)
    "architecture": (20, 30), "option": (20, 30), "flow": (None, 10),
    "k8s-topology": (30, None),
}


# ---------------------------------------------------------------- parsing
def parse_style(s):
    names, kv = [], {}
    for tok in (s or "").split(";"):
        tok = tok.strip()
        if not tok:
            continue
        if "=" in tok:
            k, v = tok.split("=", 1)
            kv[k.strip()] = v.strip()
        else:
            names.append(tok)
    return names, kv


def label_text(value, is_html):
    """Visible label text with HTML tags removed and line breaks kept."""
    if not value:
        return ""
    t = value
    if is_html or "<" in t:
        t = re.sub(r"(?i)<br\s*/?>|</(?:div|p|li|tr|h\d)>", "\n", t)
        t = re.sub(r"<[^>]+>", "", t)
        t = html.unescape(t)
    t = t.replace("\u00a0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


class Cell:
    def __init__(self, cid, value, mx):
        self.id = cid
        self.style_str = mx.get("style") or ""
        self.names, self.style = parse_style(self.style_str)
        self.raw_value = value or ""
        self.label = label_text(self.raw_value, self.style.get("html") == "1")
        self.parent = mx.get("parent")
        self.vertex = mx.get("vertex") == "1"
        self.edge = mx.get("edge") == "1"
        self.source = mx.get("source")
        self.target = mx.get("target")
        g = mx.find("mxGeometry")
        self.has_geo = g is not None
        self.relative = g is not None and g.get("relative") == "1"
        self.geo = None
        self.points, self.source_point, self.target_point = [], None, None
        if g is not None:
            self.geo = (num(g.get("x")), num(g.get("y")), num(g.get("width")), num(g.get("height")))
            for p in g.findall("mxPoint"):
                pt = (num(p.get("x")), num(p.get("y")))
                if p.get("as") == "sourcePoint":
                    self.source_point = pt
                elif p.get("as") == "targetPoint":
                    self.target_point = pt
            arr = g.find("Array")
            if arr is not None:
                self.points = [(num(p.get("x")), num(p.get("y"))) for p in arr.findall("mxPoint")]

    @property
    def shape(self):
        if "shape" in self.style:
            return self.style["shape"]
        return self.names[0] if self.names else "rect"

    def flag(self, key):
        return self.style.get(key, "").lower() in ("1", "true")

    def first_line(self):
        return self.label.split("\n", 1)[0] if self.label else ""


def decode_diagram(d):
    model = d.find("mxGraphModel")
    if model is not None:
        return model
    text = "".join(d.itertext()).strip()
    if not text:
        return None
    raw = base64.b64decode(text)
    try:
        xml = zlib.decompress(raw, -15).decode("utf-8")
    except zlib.error:
        xml = zlib.decompress(raw).decode("utf-8")
    if not xml.lstrip().startswith("<"):
        xml = urllib.parse.unquote(xml)
    return ET.fromstring(xml)


def load_pages(path):
    """Return [(page_name, mxGraphModel element)]; raises on unreadable input."""
    root = ET.parse(path).getroot()
    if root.tag == "mxGraphModel":
        return [("", root)]
    pages = []
    for i, d in enumerate(root.iter("diagram")):
        pages.append((d.get("name") or str(i + 1), decode_diagram(d)))
    return pages


# ---------------------------------------------------------------- model
class Diagram:
    def __init__(self, model):
        self.cells, self.order, self.dupes = {}, [], []
        root = model.find("root") if model is not None else None
        for el in (list(root) if root is not None else []):
            if el.tag == "mxCell":
                mx, cid, value = el, el.get("id"), el.get("value")
            else:  # <object>/<UserObject label=...><mxCell/></object>
                mx = el.find("mxCell")
                if mx is None:
                    continue
                cid, value = el.get("id"), el.get("label", el.get("value"))
            c = Cell(cid, value, mx)
            if cid in self.cells:
                self.dupes.append(cid)
                continue
            self.cells[cid] = c
            self.order.append(c)
        self.children = {}
        for c in self.order:
            self.children.setdefault(c.parent, []).append(c)
        self._abs = {}

    def get(self, cid):
        return self.cells.get(cid) if cid is not None else None

    def ancestors(self, c):
        out, seen = [], {c.id}
        p = self.get(c.parent)
        while p is not None and p.id not in seen:
            out.append(p)
            seen.add(p.id)
            p = self.get(p.parent)
        return out

    def vertex_ancestors(self, c):
        return [a for a in self.ancestors(c) if a.vertex]

    def related(self, a, b):
        return a is b or a in self.ancestors(b) or b in self.ancestors(a)

    def origin(self, c):
        """Absolute origin of the coordinate frame that c's children use."""
        if c is None or not c.vertex or c.geo is None or c.relative:
            return (0.0, 0.0)
        box = self.abs_box(c)
        return (box[0], box[1]) if box else (0.0, 0.0)

    def abs_box(self, c):
        if c.id in self._abs:
            return self._abs[c.id]
        self._abs[c.id] = None  # cycle guard
        box = None
        if c.vertex and c.geo is not None and not c.relative:
            p = self.get(c.parent)
            ox, oy = self.origin(p) if p is not None and p.vertex else (0.0, 0.0)
            x, y, w, h = c.geo
            box = (x + ox, y + oy, w, h)
        self._abs[c.id] = box
        return box

    # ---- classification
    def is_edge_label(self, c):
        p = self.get(c.parent)
        return c.vertex and (p is not None and p.edge or "edgeLabel" in c.names)

    def is_text(self, c):
        return c.shape in ("text", "edgeLabel") or "text" in c.names

    def in_legend(self, c):
        return c.flag("legend") or any(a.flag("legend") for a in self.ancestors(c))

    def is_stack(self, c):
        return c.flag("stackCopy") or any(a.flag("stackCopy") for a in self.ancestors(c))

    def is_container(self, c):
        if not c.vertex:
            return False
        sh = c.shape
        if c.flag("container") or sh in ("swimlane", "group") or "group" in c.names:
            return True
        if sh.startswith("mxgraph.aws4.group"):
            return True
        return any(k.vertex and not self.is_edge_label(k) for k in self.children.get(c.id, []))

    @staticmethod
    def is_icon(c):
        sh = c.shape
        if sh.startswith("mxgraph.aws4."):
            return not sh.startswith("mxgraph.aws4.group")
        return sh.startswith("mxgraph.kubernetes.")

    def is_decorative(self, c):
        """Icon with no label of its own, labelled by its container or a sibling text."""
        if c.flag("decorative") or c.flag("iconOnly"):
            return True
        if not self.is_icon(c) or c.label or c.geo is None:
            return False
        p = self.get(c.parent)
        if p is None or not p.vertex or max(c.geo[2], c.geo[3]) > 40:
            return False
        if p.label:
            return True
        return any(s is not c and s.vertex and self.is_text(s) and s.label
                   for s in self.children.get(p.id, []))

    def plain(self, c):
        """Vertex that takes part in geometry checks."""
        return (c.vertex and not self.is_edge_label(c) and not self.is_stack(c)
                and not self.in_legend(c) and self.abs_box(c) is not None)

    def is_node(self, c):
        """Countable node: not a container, label, legend, stack copy or decorative icon."""
        return (self.plain(c) and not self.is_container(c) and not self.is_text(c)
                and not self.is_decorative(c))

    def edges(self):
        return [c for c in self.order if c.edge and not self.in_legend(c)]

    # ---- edge paths
    def port(self, cid, style, prefix):
        c = self.get(cid)
        box = self.abs_box(c) if c is not None else None
        if box is None:
            return None
        x, y, w, h = box
        fx, fy = style.get(prefix + "X"), style.get(prefix + "Y")
        if fx is not None and fy is not None:
            return (x + num(fx, 0.5) * w, y + num(fy, 0.5) * h)
        return (x + w / 2, y + h / 2)

    def edge_path(self, e):
        """Absolute polyline (start, waypoints..., end), or None if unknown."""
        ox, oy = self.origin(self.get(e.parent))
        start = self.port(e.source, e.style, "exit")
        if start is None and e.source_point is not None:
            start = (e.source_point[0] + ox, e.source_point[1] + oy)
        end = self.port(e.target, e.style, "entry")
        if end is None and e.target_point is not None:
            end = (e.target_point[0] + ox, e.target_point[1] + oy)
        if start is None or end is None:
            return None
        return [start] + [(x + ox, y + oy) for x, y in e.points] + [end]

    @staticmethod
    def is_ortho(e):
        return (e.style.get("edgeStyle", "").lower() in ORTHO_STYLES
                or e.style.get("orthogonal") == "1")


# ---------------------------------------------------------------- geometry helpers
def overlap(a, b, tol=1.0):
    return (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > tol
            and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > tol)


def contains(outer, inner, tol=1.0):
    return (inner[0] >= outer[0] - tol and inner[1] >= outer[1] - tol
            and inner[0] + inner[2] <= outer[0] + outer[2] + tol
            and inner[1] + inner[3] <= outer[1] + outer[3] + tol)


def shrink(box, m):
    x, y, w, h = box
    return (x + m, y + m, max(w - 2 * m, 0), max(h - 2 * m, 0))


def seg_hits_box(p, q, box):
    """Liang-Barsky: does segment p-q enter the open rectangle box?"""
    x0, y0, w, h = box
    if w <= 0 or h <= 0:
        return False
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x0 + w - p[0]), (-dy, p[1] - y0), (dy, y0 + h - p[1])):
        if pp == 0:
            if qq <= 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 >= t1:
                return False
    return t1 - t0 > 1e-9


def path_hits(points, box):
    return any(seg_hits_box(points[i], points[i + 1], box) for i in range(len(points) - 1))


def route_candidates(p, q, ortho):
    """Possible rendered routes for one segment. Diagonal orthogonal segments are ambiguous."""
    if not ortho or abs(p[0] - q[0]) < 1 or abs(p[1] - q[1]) < 1:
        return [[p, q]]
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    return [[p, (q[0], p[1]), q], [p, (p[0], q[1]), q],
            [p, (mx, p[1]), (mx, q[1]), q], [p, (p[0], my), (q[0], my), q]]


def seg_cross(a, b, c, d):
    """Proper intersection point of segments ab and cd, or None (collinear ignored)."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-9:
        return None
    t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
    u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
    if 1e-6 < t < 1 - 1e-6 and 1e-6 < u < 1 - 1e-6:
        return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def inside(pt, box, m=2.0):
    return box[0] - m <= pt[0] <= box[0] + box[2] + m and box[1] - m <= pt[1] <= box[1] + box[3] + m


def hex_rgb(color):
    c = (color or "").strip().lower()
    m = re.match(r"light-dark\(\s*([^,]+),", c)
    if m:
        c = m.group(1).strip()
    if re.fullmatch(r"#[0-9a-f]{3}", c):
        c = "#" + "".join(ch * 2 for ch in c[1:])
    if re.fullmatch(r"#[0-9a-f]{6}", c):
        return c, tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return c, None


def is_neutral(color):
    c, rgb = hex_rgb(color)
    if c in WHITE_FILLS or c in ("black", "gray", "grey", "#000000"):
        return True
    return rgb is not None and max(rgb) - min(rgb) <= 30


# ---------------------------------------------------------------- linter
class Linter:
    def __init__(self, dia, kind, doc_text=None):
        self.d, self.kind, self.doc = dia, kind, doc_text
        self.out = []

    def add(self, tier, cid, msg, cells=None, element=None):
        if element is None:
            element = ", ".join(self.desc(c) for c in (cells or [])[:4]) or "-"
            if cells and len(cells) > 4:
                element += f", +{len(cells) - 4} more"
        self.out.append({"tier": tier, "id": cid, "message": msg, "element": element})

    @staticmethod
    def desc(c):
        lab = c.first_line()
        if len(lab) > 30:
            lab = lab[:29] + "..."
        return f'{c.id} "{lab}"' if lab else str(c.id)

    def run(self):
        d = self.d
        for cid in d.dupes:
            self.add(1, "V0", f"duplicate cell id {cid}", element=str(cid))
        for c in d.order:
            if c.parent is not None and c.parent not in d.cells:
                self.add(1, "V0", f"parent {c.parent} does not exist", [c])
        for check in (self.v1, self.v2, self.v3, self.g1, self.g2, self.g3, self.g4,
                      self.x1_x2, self.x3, self.c1, self.c2, self.k1, self.k2, self.k3,
                      self.f1, self.s1, self.s2_s3):
            check()
        return self.out

    # ---- V
    def v1(self):
        d = self.d
        for e in d.order:
            if not e.edge or d.in_legend(e):
                continue
            if not e.has_geo:
                self.add(1, "V1", "edge has no mxGeometry", [e])
            for end, ref, pt in (("source", e.source, e.source_point), ("target", e.target, e.target_point)):
                if ref is not None and ref not in d.cells:
                    self.add(1, "V1", f"edge {end} {ref} does not exist", [e])
                elif ref is None:
                    tier = 3 if self.kind == "sequence" and pt is not None else 1
                    self.add(tier, "V1", f"edge has no {end} cell (dangling arrow)", [e])

    def v2(self):
        d = self.d
        for c in d.order:
            if not d.plain(c) or d.is_text(c):
                continue
            p = d.get(c.parent)
            if p is None or not p.vertex or p.geo is None or p.relative:
                continue
            x, y, w, h = c.geo
            if not contains((0, 0, p.geo[2], p.geo[3]), (x, y, w, h)):
                self.add(2, "V2", f"geometry extends outside parent {p.id}", [c])

    def v3(self):
        for c in self.d.order:
            if c.vertex and c.shape == "mxgraph.aws4.resourceIcon":
                name = c.style.get("resIcon", "")
                short = name[len("mxgraph.aws4."):] if name.startswith("mxgraph.aws4.") else name
                if short not in AWS4_RESICONS:
                    self.add(1, "V3", f"unknown AWS4 resIcon '{name}' renders blank", [c])

    # ---- G
    def g1(self):
        d = self.d
        tier = 3 if self.kind == "sequence" else 1
        legend_roots = [c for c in d.order if c.vertex and c.flag("legend") and d.abs_box(c)
                        and not any(a.flag("legend") for a in d.ancestors(c))]
        cand = [c for c in d.order if d.plain(c) and not d.is_text(c)] + legend_roots
        for i, a in enumerate(cand):
            ba = d.abs_box(a)
            for b in cand[i + 1:]:
                if d.related(a, b):
                    continue
                bb = d.abs_box(b)
                if not overlap(ba, bb):
                    continue
                ca, cb = d.is_container(a), d.is_container(b)
                # a box sitting wholly inside an unrelated container is a parenting
                # issue, not a visual overlap; only border crossings count there
                if (ca and contains(ba, bb)) or (cb and contains(bb, ba)):
                    continue
                self.add(tier, "G1", "unrelated shapes overlap", [a, b])

    def g2(self):
        d = self.d
        tier = 3 if self.kind == "sequence" else 1
        obstacles = [c for c in d.order if d.is_node(c) and c.shape != "umlLifeline"
                     and not any(a.shape == "umlLifeline" for a in d.ancestors(c))]
        curved = lambda e: e.style.get("curved") == "1"  # noqa: E731
        for e in d.edges():
            pts = d.edge_path(e)
            if not pts:
                continue
            ends = [x for x in (d.get(e.source), d.get(e.target)) if x is not None]
            ortho = d.is_ortho(e) and not curved(e)
            margin = 6.0 if curved(e) else 3.0
            for o in obstacles:
                if any(d.related(o, x) for x in ends):
                    continue
                box = shrink(d.abs_box(o), margin)
                # flag only if every plausible rendering of some segment hits the box
                hit = any(all(path_hits(r, box) for r in route_candidates(pts[i], pts[i + 1], ortho))
                          for i in range(len(pts) - 1))
                if hit:
                    self.add(tier, "G2", f"edge passes through {o.id}", [e, o])

    def g3(self):
        d = self.d
        paths = []
        for e in d.edges():
            pts = d.edge_path(e)
            if pts:
                ends = [d.abs_box(x) for x in (d.get(e.source), d.get(e.target)) if x is not None]
                paths.append((e, pts, [b for b in ends if b]))
        crossings, pairs = 0, []
        for i, (e1, p1, b1) in enumerate(paths):
            for e2, p2, b2 in paths[i + 1:]:
                n = 0
                for a, b in zip(p1, p1[1:]):
                    for c, dd in zip(p2, p2[1:]):
                        pt = seg_cross(a, b, c, dd)
                        if pt and not any(inside(pt, bx) for bx in b1 + b2):
                            n += 1
                if n:
                    crossings += n
                    pairs.append(f"{e1.id}x{e2.id}")
        if crossings > 3:
            self.add(2, "G3", f"{crossings} edge crossings (max 3)", element=", ".join(pairs[:6]))

    def g4(self):
        d = self.d
        xs, ys = [], []
        for c in d.order:
            if c.vertex and not d.is_edge_label(c):
                b = d.abs_box(c)
                if b:
                    xs += [b[0], b[0] + b[2]]
                    ys += [b[1], b[1] + b[3]]
        for e in d.order:
            if e.edge:
                pts = d.edge_path(e) or []
                xs += [p[0] for p in pts]
                ys += [p[1] for p in pts]
        if not xs:
            return
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w > 1600:
            self.add(2, "G4", f"canvas is {w:.0f}px wide (max 1600)")
        if h > 0 and not 0.4 <= w / h <= 3.0:
            self.add(2, "G4", f"aspect ratio {w / h:.2f} outside 0.4-3.0 ({w:.0f}x{h:.0f})")

    # ---- X
    def x1_x2(self):
        d = self.d
        for c in d.order:
            if not (c.vertex or c.edge) or d.in_legend(c):
                continue
            if c.label.strip().lower() in PLACEHOLDERS:
                self.add(1, "X1", f"placeholder label '{c.label}'", [c])
                continue
            if not c.vertex or c.label or d.is_edge_label(c) or d.is_stack(c) or d.is_decorative(c):
                continue
            if d.is_icon(c):
                self.add(1, "X2", "icon has no label", [c])
                continue
            if d.is_container(c) or c.geo is None or min(c.geo[2], c.geo[3]) <= 24:
                continue  # containers, markers (start/end dots, activation bars)
            if c.shape in ("line", "image") or d.abs_box(c) is None:
                continue
            self.add(1, "X1", "empty label on a vertex", [c])

    def x3(self):
        d = self.d
        for c in d.order:
            if not c.label or not d.plain(c) or c.shape == "umlActor" or d.is_icon(c):
                continue
            s = c.style
            if s.get("verticalLabelPosition", "middle") in ("bottom", "top") or \
                    s.get("labelPosition", "center") in ("left", "right"):
                continue
            fs = num(s.get("fontSize"), 11.0) or 11.0
            bold = int(num(s.get("fontStyle"), 0)) & 1
            cw = 0.55 * fs * (1.07 if bold else 1.0)
            sp = num(s.get("spacing"), 2.0)
            w, h = c.geo[2], c.geo[3]
            avail_w = w - 2 * sp - num(s.get("spacingLeft")) - num(s.get("spacingRight"))
            avail_h = h - 2 * sp - num(s.get("spacingTop")) - num(s.get("spacingBottom"))
            lines = c.label.split("\n")
            if avail_w <= 0:
                continue
            wrap = s.get("whiteSpace") == "wrap"
            if d.is_container(c) or not wrap:
                need = max(len(ln) for ln in lines) * cw
                if need > avail_w * 1.05 + 2:
                    self.add(2, "X3", f"label ~{need:.0f}px wide in a {avail_w:.0f}px box", [c])
                continue
            n_lines, too_wide = 0, False
            for ln in lines:
                cur = 0.0
                n_lines += 1
                for word in ln.split(" "):
                    ww = len(word) * cw
                    if ww > avail_w * 1.05 + 2:
                        too_wide = True
                    if cur and cur + cw + ww > avail_w:
                        n_lines += 1
                        cur = ww
                    else:
                        cur = cur + cw + ww if cur else ww
            need_h = n_lines * fs * 1.2
            if too_wide:
                self.add(2, "X3", "a word in the label is wider than its box", [c])
            elif need_h > avail_h * 1.05 + 2:
                self.add(2, "X3", f"label needs ~{n_lines} lines ({need_h:.0f}px) in a {avail_h:.0f}px box", [c])

    # ---- C
    def c1(self):
        d = self.d
        dashed = [e for e in d.edges() if e.flag("dashed")]
        solid = [e for e in d.edges() if not e.flag("dashed")]
        if not dashed or not solid:
            return
        if any(c.flag("legend") or "watch or notify" in c.label.lower() for c in d.order):
            return
        tier = 3 if self.kind in OTHER_GEN else 2
        self.add(tier, "C1", "solid and dashed edges but no legend", [dashed[0], solid[0]])

    def c2(self):
        d = self.d
        tier = 3 if self.kind in OTHER_GEN else 2
        stencil = lambda c: c.shape.startswith(("mxgraph.aws4.", "mxgraph.kubernetes."))  # noqa: E731
        fills, meaningful = {}, set()
        for c in d.order:
            if not (c.vertex or c.edge) or stencil(c):
                continue
            for key in ("fillColor", "strokeColor", "fontColor"):
                v = c.style.get(key)
                if v and not is_neutral(v) and hex_rgb(v)[0] not in BOUNDARY_COLORS:
                    meaningful.add(hex_rgb(v)[0])
            if c.vertex and not d.in_legend(c) and not d.is_edge_label(c):
                f = hex_rgb(c.style.get("fillColor", ""))[0]
                if f not in WHITE_FILLS and f not in BOUNDARY_COLORS:
                    fills.setdefault(f, []).append(c)
        for f, cells in sorted(fills.items()):
            self.add(tier, "C2", f"fill {f} is not a house color "
                                 "(white, none, yellow boundaries, AWS icon fills)", cells)
        if len(meaningful) > 6:
            self.add(tier, "C2", f"{len(meaningful)} meaningful colors (max 6): "
                                 + ", ".join(sorted(meaningful)))

    # ---- K
    def k1(self):
        warn, fail = DENSITY.get(self.kind, (None, None))
        nodes = [c for c in self.d.order if self.d.is_node(c)]
        n = len(nodes)
        if fail is not None and n > fail:
            self.add(1, "K1", f"{n} nodes in a {self.kind} diagram (max {fail}); split it")
        elif warn is not None and n > warn:
            self.add(2, "K1", f"{n} nodes in a {self.kind} diagram (warn above {warn})")

    def k2(self):
        d = self.d
        deepest, depth = None, 0
        for c in d.order:
            if d.plain(c) and not d.is_text(c) and not d.is_decorative(c):
                n = 1 + len(d.vertex_ancestors(c))
                if n > depth:
                    deepest, depth = c, n
        if depth > 4:
            chain = " > ".join(a.id for a in reversed(d.vertex_ancestors(deepest)))
            self.add(2, "K2", f"nesting depth {depth} (max 4): {chain} > {deepest.id}", [deepest])

    def k3(self):
        d = self.d
        bad, families = {}, set()
        for c in d.order:
            if not c.vertex or d.is_edge_label(c) or d.in_legend(c):
                continue
            sh = c.shape
            if sh.startswith("mxgraph.aws4."):
                families.add("aws4")
                continue
            if sh.startswith("mxgraph.kubernetes."):
                continue
            if re.match(r"mxgraph\.aws\d?\.", sh):
                families.add(sh.split(".")[1])
            if sh in ALLOWED_PLAIN_SHAPES:
                continue
            bad.setdefault(sh, []).append(c)
        mixed = len(families) > 1
        for sh, cells in sorted(bad.items()):
            legacy = re.match(r"mxgraph\.aws\d?\.", sh) is not None
            if legacy:
                tier, why = 2, "mixed AWS icon sets" if mixed else "legacy AWS icon set"
            elif self.kind == "k8s-topology" and sh == "image":
                continue
            else:
                allowed_uml = self.kind in ("sequence", "state") and sh in UML_SHAPES
                if allowed_uml:
                    continue
                tier, why = (3 if self.kind in OTHER_GEN else 2), "shape not in the allowlist"
            self.add(tier, "K3", f"{why}: {sh}", cells)

    # ---- F
    def f1(self):
        d = self.d
        missing = [c for c in d.order if (c.vertex or c.edge) and c.label
                   and c.style.get("fontFamily", "").lower() != "helvetica"]
        if missing:
            tier = 3 if self.kind in OTHER_GEN else 2
            self.add(tier, "F1", f"{len(missing)} labelled cells lack fontFamily=Helvetica", missing)

    # ---- S
    def step_tokens(self):
        """[(token, base_number, cell)] for numbered edge labels (incl. edgeLabel children)."""
        d, out = self.d, []
        for c in d.order:
            if d.in_legend(c):
                continue
            if c.edge or d.is_edge_label(c):
                m = STEP_RE.match(c.first_line())
                if m:
                    out.append((m.group(1) + m.group(2) + "'" * len(m.group(3)), int(m.group(1)), c))
        return out

    def s1(self):
        if self.doc is None:
            return
        d = self.d
        doc = normalize(re.sub(r"[*`]", "", self.doc))
        tier = 2 if self.kind == "k8s-topology" else 1
        missing = {}
        for c in d.order:
            if not c.vertex or not c.label or d.is_edge_label(c) or d.in_legend(c) or d.is_stack(c):
                continue
            first = STEP_RE.sub("", c.first_line())
            key = normalize(first)
            if key and key not in doc:
                missing.setdefault(first, []).append(c)
        for lab, cells in missing.items():
            self.add(tier, "S1", f"label '{lab}' does not appear in the doc", cells)

    def s2_s3(self):
        steps = self.step_tokens()
        if not steps:
            return
        nums = sorted({n for _, n, _ in steps})
        expect = list(range(nums[0], nums[-1] + 1))
        if nums[0] not in (0, 1):
            self.add(1, "S2", f"steps start at {nums[0]}, not 0 or 1",
                     [c for _, n, c in steps if n == nums[0]])
        if nums != expect:
            gaps = [str(n) for n in expect if n not in nums]
            self.add(1, "S2", "step numbers have gaps: missing " + ", ".join(gaps),
                     element="steps " + ", ".join(sorted({t for t, _, _ in steps}, key=step_key)))
        if self.doc is None:
            return
        tokens = {t for t, _, _ in steps}
        want = {len(tokens), len(nums), len([n for n in nums if n != 0])}
        lists = ordered_list_lengths(self.doc)
        if not any(n in want for n in lists):
            found = ", ".join(map(str, lists)) or "none"
            self.add(2, "S3", f"no ordered list in the doc walks the {len(tokens)} steps "
                              f"(ordered list lengths found: {found})")


def step_key(t):
    m = re.match(r"(\d+)(.*)", t)
    return (int(m.group(1)), m.group(2)) if m else (0, t)


def normalize(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def ordered_list_lengths(text):
    """Item counts of top-level ordered lists in markdown text (code fences skipped)."""
    lengths, cur, fence = [], 0, False
    for line in text.splitlines():
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
            if cur:
                lengths.append(cur)
                cur = 0
            continue
        if fence:
            continue
        if LIST_ITEM_RE.match(line):
            cur += 1
        elif not line.strip() or (cur and re.match(r"^\s{2,}\S", line)):
            continue
        elif cur:
            lengths.append(cur)
            cur = 0
    if cur:
        lengths.append(cur)
    return lengths


# ---------------------------------------------------------------- entry points
def lint_file(path, kind="architecture", doc_text=None):
    """Lint one .drawio file. Returns a list of finding dicts with a 'path' key."""
    try:
        pages = load_pages(path)
    except (ET.ParseError, OSError, ValueError, zlib.error) as exc:
        return [{"path": path, "tier": 1, "id": "V0", "message": f"cannot parse: {exc}", "element": "-"}]
    if not pages:
        return [{"path": path, "tier": 1, "id": "V0", "message": "no <diagram> pages", "element": "-"}]
    findings = []
    for name, model in pages:
        where = path if len(pages) == 1 else f"{path}#{name}"
        dia = Diagram(model)
        if "0" not in dia.cells and not dia.order:
            findings.append({"path": where, "tier": 1, "id": "V0", "message": "empty diagram", "element": "-"})
            continue
        for f in Linter(dia, kind, doc_text).run():
            findings.append({"path": where, **f})
    return findings


def format_line(f):
    return f"{f['path']}: [T{f['tier']} {f['id']}] {f['message']} | {f['element']}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Structural lint for /draw .drawio files.")
    ap.add_argument("file")
    ap.add_argument("--kind", choices=KINDS, default="architecture")
    ap.add_argument("--doc", help="markdown doc the diagram is embedded in (enables S1, S3)")
    ap.add_argument("--json", action="store_true", help="print findings as a JSON list")
    args = ap.parse_args(argv)
    doc_text = None
    if args.doc:
        try:
            with open(args.doc, encoding="utf-8") as fh:
                doc_text = fh.read()
        except OSError as exc:
            ap.error(f"cannot read --doc: {exc}")
    findings = lint_file(args.file, args.kind, doc_text)
    findings.sort(key=lambda f: (f["path"], f["tier"], f["id"]))
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(format_line(f))
    return 1 if any(f["tier"] == 1 for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
