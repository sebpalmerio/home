#!/usr/bin/env python3
"""Mechanical linter for /write architecture docs (GitHub-flavored Markdown).

Implements only the rules from the /write rulebook that can be checked
reliably without judgment. Rule IDs and tiers follow references/rules.md.

Usage:
    python3 lint.py <doc.md> [--type lld|hld|decision|product] [--json] [--fix]

Exit code is 1 if any T1 finding remains, else 0.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Word lists (keep in sync with references/rules.md)
# ---------------------------------------------------------------------------

# P3 banned hedges.
HEDGES = (
    "probably", "perhaps", "maybe", "likely", "possibly", "potentially",
    "arguably", "hopefully", "it seems", "we think", "we believe", "we feel",
)

# P8 sentence-initial filler.
FILLERS = (
    "Furthermore", "Moreover", "Additionally", "In addition", "Also",
    "Note that", "It is worth noting", "It should be noted", "Importantly",
    "Basically", "Essentially", "In this section", "As mentioned",
    "In summary", "In conclusion",
)

# P10 marketing and intensifier words.
MARKETING = (
    "seamless", "robust", "powerful", "easy", "easily", "simply",
    "revolutionary", "game-changing", "cutting-edge", "best-in-class",
    "world-class", "leverage", "very", "extremely",
)

# P1 capitalized RFC 2119 keywords.
RFC2119 = ("MUST", "SHOULD", "SHALL", "REQUIRED", "MAY")

# S12 banned headings (whole-heading match, case-insensitive).
BANNED_HEADINGS = (
    "Conclusion", "Conclusions", "Summary", "Executive Summary", "TL;DR",
    "TLDR", "FAQ", "FAQs", "Risks", "Next Steps",
)

# O1 meta openers and banned opening sections.
META_OPENERS = (
    "This document", "This doc", "In this document", "In this doc",
    "The purpose of",
)
META_SECTIONS = ("Purpose", "Document Goal", "Document Goals")

# F1 check and cross marks allowed inside table cells only.
ALLOWED_TABLE_MARKS = ("✅", "❌")

# F13 raw HTML tag names (known tags only, to avoid flagging comparisons).
HTML_TAGS = (
    "a", "abbr", "audio", "b", "big", "blockquote", "bold", "br", "button",
    "caption", "center", "code", "col", "colgroup", "dd", "del", "details",
    "div", "dl", "dt", "em", "figcaption", "figure", "font", "h1", "h2",
    "h3", "h4", "h5", "h6", "highlight", "hr", "i", "iframe", "img",
    "input", "ins", "kbd", "label", "li", "mark", "nobr", "ol", "p", "path",
    "picture", "pre", "s", "script", "section", "small", "source", "span",
    "strike", "strong", "style", "sub", "summary", "sup", "svg", "table",
    "tbody", "td", "tfoot", "th", "thead", "tr", "u", "ul", "video",
)

# P5 first-person limits per --type: (max we, we tier, max I, I tier).
PERSON_LIMITS: Dict[Optional[str], Tuple[int, int, int, int]] = {
    "lld": (2, 1, 0, 1),
    "hld": (2, 1, 0, 1),
    "product": (2, 1, 0, 1),
    "decision": (4, 2, 2, 1),
    None: (4, 2, 2, 1),  # no --type: lenient limits
}

# Words before a standalone "I" that make it a roman numeral, not a pronoun.
ROMAN_CONTEXT = ("phase", "type", "tier", "option", "part", "appendix", "stage", "step", "level", "class")

# S4 H2 orders: (heading, required). "Option" stands for any `Option <N>:` H2.
H2_ORDERS: Dict[str, List[Tuple[str, bool]]] = {
    "lld": [
        ("Motivation", True), ("Terminology", False), ("Scope", True),
        ("Tenets", True), ("Design", True), ("Observability", False),
        ("Alternatives Considered", True), ("Open Questions", False),
        ("References", False),
    ],
    "hld": [
        ("Overview", True), ("Background", True), ("Requirements", True),
        ("Terminology", False), ("What Changes", True),
        ("Architecture", True), ("User Experience", False),
        ("Components", True), ("Risks and Mitigations", True),
        ("Work Breakdown", False), ("Open Questions", False),
        ("References", True),
    ],
    "product": [
        ("The Opportunity", True), ("The Product", True), ("Use Cases", True),
        ("Evidence of Customer Need", True), ("Differentiation", True),
        ("Roadmap", False), ("Open Questions", False), ("References", True),
    ],
    "decision-option": [
        ("Background", True), ("Requirements Any Option Must Satisfy", False),
        ("Option", True), ("Effort Estimates", False),
        ("Open Questions", False), ("References", True),
    ],
    "decision-matrix": [
        ("Background", True), ("Decision Summary", True),
        ("Connected Components", True), ("User Experience", True),
        ("Effort Estimate", True), ("Decision Matrix", True),
        ("Open Questions", False), ("References", True),
    ],
}
H2_ORDER_RULE = {
    "lld": ("S4a", 2), "decision-option": ("S4c", 2),
    "decision-matrix": ("S4c", 2), "hld": ("S4b", 3), "product": ("S4d", 3),
}

# S16 sections exempt from the lead-in requirement.
LEADIN_EXEMPT = (
    "terminology", "scope", "out of scope", "tenets", "goals", "non-goals",
    "references", "open questions",
)

OPEN_QUESTIONS_HEADER = ["question", "why it matters", "what would confirm it", "owner"]

CURLY_QUOTES = {"“": '"', "”": '"', "‘": "'", "’": "'"}

# S15 words that stay lowercase in Title Case.
SMALL_WORDS = {
    "a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as",
    "at", "by", "in", "of", "off", "on", "per", "to", "up", "via", "vs",
    "with", "from", "into", "over", "than", "onto",
}

# P6 distribution stats need a minimum sample to avoid noise on short docs.
MIN_SENTENCES_FOR_STATS = 25

ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "vs.", "cf.", "approx.")

# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

FENCE_RE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
HR_RE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])(?:\s+(.*))?$")
QUOTE_RE = re.compile(r"^\s{0,3}>\s?(.*)$")
REFDEF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+\S+")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
LINK_RE = re.compile(r"!?\[([^\]]*)\]\(\s*<?([^)\s>]*)>?(?:\s+\"[^\"]*\")?\s*\)")
REFLINK_RE = re.compile(r"\[([^\]]+)\]\[[^\]]*\]")
AUTOLINK_RE = re.compile(r"<(?:https?|ftp|mailto):[^>\s]+>", re.I)
URL_RE = re.compile(r"\b(?:https?://|www\.)[^\s<>()\[\]`]+", re.I)
COMMENT_RE = re.compile(r"<!--.*?-->")
HTML_TAG_RE = re.compile(
    r"</?(%s)(?:\s[^<>]*)?/?>" % "|".join(sorted(HTML_TAGS, key=len, reverse=True)), re.I
)
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿️〰〽㊗㊙]"
)
SPLICE_RE = re.compile(r"(?<![\w.@/:\-])([a-z]{2,})\.([A-Z][a-z]+)(?![\w.(])")
DOUBLE_DET_RE = re.compile(r"\b(?i:a|an|the)\s+(?:a|an|the)\b")
DOUBLE_SPACE_RE = re.compile(r"\S {2,}\S")
RESIDUE_TOKEN_RE = re.compile(r"\bTBD\b|\bTODO\b|\?\?\?")
TEMP_ANCHOR_RE = re.compile(r"\]\(#temp[:\-_]|#temp:", re.I)
RFC_RE = re.compile(r"\b(%s)\b" % "|".join(RFC2119))
HEDGE_RE = re.compile(r"\b(%s)\b" % "|".join(h.replace(" ", r"\s+") for h in HEDGES), re.I)
FILLER_RE = re.compile(r"^(%s)\b" % "|".join(re.escape(f) for f in sorted(FILLERS, key=len, reverse=True)))
CONTRACTION_RE = re.compile(
    r"\b[A-Za-z]+(?:n['’]t|['’](?:re|ve|ll|d|m))\b"
    r"|\b(?:it|that|there|what|here|who|let|he|she|where)['’]s\b",
    re.I,
)
QUESTION_RE = re.compile(r"(?<!\?)\?(?!\?)(?=[\s)*_\]]|$)")
QUOTED_RE = re.compile(r"\"[^\"]*\"|“[^”]*”")
EM_DASH_RE = re.compile("—")
SPACED_DASH_RE = re.compile(" – | -- ")
YOU_RE = re.compile(r"\b(you|your|yours|yourself|yourselves)\b", re.I)
WE_RE = re.compile(r"\bwe\b", re.I)
I_RE = re.compile(r"(?<![\w/.\-])I(?![\w/\-])")
UNCONFIRMED_RE = re.compile(r"\bunconfirmed\b", re.I)
OXFORD_RE = re.compile(
    r"\b[\w-]+, (?:(?!(?:and|or)\b)[\w-]+ )?(?!(?:and|or)\b)[\w-]+, "
    r"(?:(?!(?:and|or)\b)[\w-]+ )?(?!(?:and|or)\b)[\w-]+ (?:and|or) \w"
)
SEQ_HEADING_RE = re.compile(r"^(Option|Step|Phase)\s+([0-9]+|[A-Z])\b")
OPTION_H2_RE = re.compile(r"^option\s+[a-z0-9]+\s*:", re.I)
META_PARA_RE = re.compile(r"^(\*\*[^*]+:\*\*|\*[^*].*\*$)")
WORD_RE = re.compile(r"[A-Za-z0-9][\w'’\-]*")


def _marketing_pattern(word: str) -> str:
    """Return a regex alternative matching a marketing word and simple inflections."""
    w = re.escape(word)
    if word.endswith("e"):
        return w[:-1] + r"(?:e|es|ed|ing|ely)"
    return w + r"(?:s|ly)?"


MARKETING_RE = re.compile(r"\b(%s)\b" % "|".join(_marketing_pattern(w) for w in MARKETING), re.I)
META_OPENER_RE = re.compile(
    r"^(%s)\b" % "|".join(re.escape(m) for m in sorted(META_OPENERS, key=len, reverse=True)), re.I
)

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    """One lint finding."""

    line: int
    tier: str
    rule: str
    message: str
    excerpt: str = ""


@dataclass
class Line:
    """One source line with its block classification."""

    no: int
    raw: str
    kind: str = "prose"
    code_free: str = ""
    text: str = ""
    level: int = 0
    lang: str = ""
    indent: int = 0
    comment: bool = False
    cells: List[str] = field(default_factory=list)
    h2: str = ""
    h2_line: int = 0
    heading: str = ""
    heading_line: int = 0


@dataclass
class Table:
    """A GFM table block."""

    start: int
    header: List[str]
    rows: List[Tuple[int, List[str], str]]
    h2: str
    h2_line: int
    heading: str
    heading_line: int


@dataclass
class Para:
    """A prose paragraph, list item, or blockquote group."""

    kind: str
    parts: List[Tuple[int, str]] = field(default_factory=list)
    raw: List[str] = field(default_factory=list)
    h2: str = ""

    @property
    def text(self) -> str:
        return " ".join(t for _, t in self.parts)

    def line_at(self, offset: int) -> int:
        """Map an offset in self.text to a source line number."""
        pos = 0
        for no, t in self.parts:
            pos += len(t) + 1
            if offset < pos:
                return no
        return self.parts[-1][0]


@dataclass
class Doc:
    """Parsed document."""

    path: str
    lines: List[Line]
    tables: List[Table]
    paras: List[Para]
    headings: List[Line]


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def norm(title: str) -> str:
    """Normalize a heading for comparison."""
    t = re.sub(r"\[Preferred\]", "", title, flags=re.I)
    t = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", t.strip())
    t = re.sub(r"[\s.:!]+$", "", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def strip_prose(text: str) -> str:
    """Remove inline code, link targets, and URLs so only prose remains."""
    text = INLINE_CODE_RE.sub("CODE", text)
    text = LINK_RE.sub(lambda m: m.group(1), text)
    text = REFLINK_RE.sub(lambda m: m.group(1), text)
    text = AUTOLINK_RE.sub("URL", text)
    return URL_RE.sub("URL", text)


def is_table_sep(text: str) -> bool:
    """Return True if text is a GFM table delimiter row."""
    s = text.strip()
    if "|" not in s:
        return False
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    cells = s.split("|")
    return bool(cells) and all(re.match(r"^\s*:?-+:?\s*$", c) for c in cells)


def split_cells(row: str) -> List[str]:
    """Split a table row into stripped cell strings."""
    s = row.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def clip(text: str, n: int = 100) -> str:
    """Shorten text for an excerpt."""
    text = text.strip()
    return text if len(text) <= n else text[: n - 3] + "..."


def around(text: str, start: int, end: int) -> str:
    """Excerpt a window of text around [start, end)."""
    s = max(0, start - 30)
    e = min(len(text), end + 30)
    out = text[s:e].strip()
    if s > 0:
        out = "..." + out
    if e < len(text):
        out += "..."
    return out


def split_sentences(text: str) -> List[Tuple[int, str]]:
    """Split prose into (offset, sentence) pairs."""
    masked = text
    for abbr in ABBREVIATIONS:
        masked = re.sub(re.escape(abbr), lambda m: m.group(0).replace(".", "\x01"), masked, flags=re.I)
    out = []
    start = 0
    for m in re.finditer(r"[.!?]+[\"')\]*_]*(?=\s|$)", masked):
        end = m.end()
        rest = masked[end:].lstrip()
        if rest and not re.match(r"[A-Z0-9\"'(\[*_`]", rest):
            continue
        sent = text[start:end]
        if sent.strip():
            out.append((start + len(sent) - len(sent.lstrip()), sent.strip()))
        start = end
    tail = text[start:]
    if tail.strip():
        out.append((start + len(tail) - len(tail.lstrip()), tail.strip()))
    return out


def word_count(text: str) -> int:
    """Count words in a sentence."""
    return len(WORD_RE.findall(text))


def lead_strip(text: str) -> str:
    """Strip leading emphasis and quote markup from a sentence."""
    return re.sub(r"^[\s*_\"'(\[]+", "", text)


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def parse(text: str, path: str = "<doc>") -> Doc:
    """Classify every line and build tables, paragraphs, and headings."""
    raw_lines = text.split("\n")
    lines: List[Line] = []
    in_fence = False
    fchar, flen = "", 0
    in_comment = False
    h2, h2_line, heading, heading_line = "", 0, "", 0

    for idx, raw in enumerate(raw_lines):
        ln = Line(no=idx + 1, raw=raw)
        if in_fence:
            m = FENCE_RE.match(raw)
            if m and m.group(2)[0] == fchar and len(m.group(2)) >= flen and not m.group(3).strip():
                ln.kind = "fence_close"
                in_fence = False
            else:
                ln.kind = "fence_body"
            _attach(ln, h2, h2_line, heading, heading_line)
            lines.append(ln)
            continue

        m = FENCE_RE.match(raw)
        if m and not in_comment and not (m.group(2)[0] == "`" and "`" in m.group(3)):
            ln.kind = "fence_open"
            ln.lang = m.group(3).strip()
            fchar, flen = m.group(2)[0], len(m.group(2))
            in_fence = True
            _attach(ln, h2, h2_line, heading, heading_line)
            lines.append(ln)
            continue

        content = INLINE_CODE_RE.sub("CODE", raw)
        if in_comment:
            j = content.find("-->")
            if j < 0:
                ln.kind = "comment"
                _attach(ln, h2, h2_line, heading, heading_line)
                lines.append(ln)
                continue
            content = content[j + 3:]
            in_comment = False
        if "<!--" in content:
            ln.comment = True
        content = COMMENT_RE.sub("", content)
        k = content.find("<!--")
        if k >= 0:
            content = content[:k]
            in_comment = True
        ln.code_free = content

        prev = lines[-1] if lines else None
        nxt = raw_lines[idx + 1] if idx + 1 < len(raw_lines) else ""
        hm = HEADING_RE.match(content)
        lm = LIST_RE.match(content)
        qm = QUOTE_RE.match(content)

        if not content.strip():
            ln.kind = "comment" if ln.comment else "blank"
        elif hm:
            ln.kind = "heading"
            ln.level = len(hm.group(1))
            ln.text = strip_prose(hm.group(2) or "")
            if ln.level <= 2:
                h2, h2_line = (ln.text if ln.level == 2 else ""), ln.no
            heading, heading_line = ln.text, ln.no
        elif "|" in content and (
            is_table_sep(content)
            or is_table_sep(nxt)
            or (prev is not None and prev.kind in ("table_row", "table_sep"))
        ):
            ln.kind = "table_sep" if is_table_sep(content) else "table_row"
            ln.cells = [strip_prose(c) for c in split_cells(content)]
        elif HR_RE.match(content):
            ln.kind = "hr"
        elif REFDEF_RE.match(content):
            ln.kind = "refdef"
        elif qm:
            ln.kind = "quote"
            ln.text = strip_prose(qm.group(1)).strip()
        elif lm:
            ln.kind = "list"
            ln.indent = len(lm.group(1).replace("\t", "    "))
            ln.text = strip_prose(lm.group(3) or "").strip()
        elif prev is not None and prev.kind in ("list", "list_cont"):
            ln.kind = "list_cont"
            ln.text = strip_prose(content).strip()
        else:
            ln.kind = "prose"
            ln.text = strip_prose(content).strip()
        _attach(ln, h2, h2_line, heading, heading_line)
        lines.append(ln)

    headings = [ln for ln in lines if ln.kind == "heading"]
    return Doc(path, lines, _build_tables(lines), _build_paras(lines), headings)


def _attach(ln: Line, h2: str, h2_line: int, heading: str, heading_line: int) -> None:
    """Record section context on a line."""
    ln.h2, ln.h2_line, ln.heading, ln.heading_line = h2, h2_line, heading, heading_line


def _build_tables(lines: List[Line]) -> List[Table]:
    """Group consecutive table lines into Table objects."""
    tables: List[Table] = []
    i = 0
    while i < len(lines):
        if lines[i].kind not in ("table_row", "table_sep"):
            i += 1
            continue
        block = []
        while i < len(lines) and lines[i].kind in ("table_row", "table_sep"):
            block.append(lines[i])
            i += 1
        first = block[0]
        if len(block) >= 2 and block[1].kind == "table_sep":
            header, body = first.cells, block[2:]
        else:
            header, body = [], [b for b in block if b.kind == "table_row"]
        rows = [(b.no, b.cells, b.raw) for b in body if b.kind == "table_row"]
        tables.append(Table(first.no, header, rows, first.h2, first.h2_line, first.heading, first.heading_line))
    return tables


def _build_paras(lines: List[Line]) -> List[Para]:
    """Group prose lines into paragraphs, list items, and quotes."""
    paras: List[Para] = []
    cur: Optional[Para] = None
    for ln in lines:
        if ln.kind == "prose":
            if cur is None or cur.kind != "prose":
                cur = Para("prose", h2=ln.h2)
                paras.append(cur)
        elif ln.kind == "list":
            cur = Para("list", h2=ln.h2)
            paras.append(cur)
        elif ln.kind == "list_cont":
            if cur is None or cur.kind != "list":
                cur = Para("prose", h2=ln.h2)
                paras.append(cur)
        elif ln.kind == "quote":
            if cur is None or cur.kind != "quote":
                cur = Para("quote", h2=ln.h2)
                paras.append(cur)
        else:
            cur = None
            continue
        cur.parts.append((ln.no, ln.text))
        cur.raw.append(ln.raw)
    return paras


def prose_units(doc: Doc, include_tables: bool = True):
    """Yield (line_no, text, kind, line) for every prose-bearing text unit."""
    for ln in doc.lines:
        if ln.kind in ("prose", "list", "list_cont", "quote", "heading"):
            yield ln.no, ln.text, ln.kind, ln
        elif include_tables and ln.kind == "table_row":
            for c in ln.cells:
                yield ln.no, c, "cell", ln


def is_meta_para(p: Para) -> bool:
    """Return True for metadata-block or subtitle paragraphs."""
    return all(META_PARA_RE.match(t.strip()) for _, t in p.parts if t.strip())


# ---------------------------------------------------------------------------
# T1 structure checks
# ---------------------------------------------------------------------------


def check_s1(doc: Doc) -> List[Finding]:
    """S1: exactly one H1, on line 1; extra H1 only as an appendix separator."""
    out = []
    h1s = [h for h in doc.headings if h.level == 1]
    first = doc.lines[0] if doc.lines else None
    if first is None or not (first.kind == "heading" and first.level == 1):
        out.append(Finding(1, "T1", "S1", "line 1 must be the H1 title", clip(first.raw if first else "")))
    for h in h1s:
        if h.no == 1:
            continue
        if re.match(r"^(Appendix\b|Reference Appendices$)", h.text.strip()):
            continue
        if first is None or first.kind != "heading" or first.level != 1:
            if h is h1s[0]:
                continue
        out.append(Finding(h.no, "T1", "S1", "extra H1; only `# Appendix...` or `# Reference Appendices` allowed", clip(h.raw)))
    return out


def check_s14(doc: Doc) -> List[Finding]:
    """S14: heading levels descend one step, max H4, contiguous sequences."""
    out = []
    prev = 1
    for h in doc.headings:
        if h.level > 4:
            out.append(Finding(h.no, "T1", "S14", "heading deeper than H4", clip(h.raw)))
        if h.level > prev + 1:
            out.append(Finding(h.no, "T1", "S14", "heading level skips from H%d to H%d" % (prev, h.level), clip(h.raw)))
        prev = h.level
    out.extend(_check_sequences(doc))
    return out


def _check_sequences(doc: Doc) -> List[Finding]:
    """S14: Option/Step/Phase heading labels are contiguous under one parent."""
    out = []
    groups: Dict[Tuple[str, int, int], List[Tuple[Line, str]]] = {}
    parents: Dict[int, int] = {}
    for h in doc.headings:
        parents[h.level] = h.no
        for lvl in list(parents):
            if lvl > h.level:
                del parents[lvl]
        m = SEQ_HEADING_RE.match(h.text.strip())
        if m:
            parent = max((parents[l] for l in parents if l < h.level), default=0)
            groups.setdefault((m.group(1), h.level, parent), []).append((h, m.group(2)))
    for (kw, _, _), items in groups.items():
        labels = [lab for _, lab in items]
        if all(l.isdigit() for l in labels):
            nums = [int(l) for l in labels]
            expected = list(range(nums[0], nums[0] + len(nums)))
            ok = nums[0] in (0, 1) and nums == expected
        elif all(l.isalpha() for l in labels):
            expected_l = [chr(ord("A") + i) for i in range(len(labels))]
            ok = labels == expected_l
        else:
            ok = False
        if not ok:
            h = items[0][0]
            out.append(Finding(h.no, "T1", "S14", "%s labels are not contiguous: %s" % (kw, ", ".join(labels)), clip(h.raw)))
    return out


def check_s12(doc: Doc) -> List[Finding]:
    """S12: banned headings (whole-heading match)."""
    banned = {b.lower() for b in BANNED_HEADINGS}
    return [
        Finding(h.no, "T1", "S12", "banned heading", clip(h.raw))
        for h in doc.headings
        if norm(h.text) in banned
    ]


def check_s19(doc: Doc) -> List[Finding]:
    """S19: edit residue detectors (a, c, e, f, g, i, j, k)."""
    out = []
    literal = indented_code([ln.raw for ln in doc.lines])
    for ln in doc.lines:
        if ln.comment or (ln.kind == "comment" and ln.raw.strip().startswith("<!--")):
            out.append(Finding(ln.no, "T1", "S19", "HTML comment", clip(ln.raw)))
        if ln.kind in ("fence_open", "fence_body", "fence_close", "comment", "blank"):
            continue
        if TEMP_ANCHOR_RE.search(ln.code_free):
            out.append(Finding(ln.no, "T1", "S19", "temporary anchor", clip(ln.raw)))
        if ln.kind == "heading" and "~~" in ln.raw:
            out.append(Finding(ln.no, "T1", "S19", "strikethrough in heading", clip(ln.raw)))
    for no, text, kind, ln in prose_units(doc):
        for m in SPLICE_RE.finditer(text):
            out.append(Finding(no, "T1", "S19", "spliced sentence (word.Word)", around(text, m.start(), m.end())))
        for m in DOUBLE_DET_RE.finditer(text):
            out.append(Finding(no, "T1", "S19", "doubled determiner", around(text, m.start(), m.end())))
        for m in RESIDUE_TOKEN_RE.finditer(text):
            out.append(Finding(no, "T1", "S19", "placeholder residue %s" % m.group(0), around(text, m.start(), m.end())))
        if DOUBLE_SPACE_RE.search(text) and not literal[no - 1]:
            m = DOUBLE_SPACE_RE.search(text)
            out.append(Finding(no, "T1", "S19", "double space in prose (auto-fixable with --fix)", around(text, m.start(), m.end())))
    for t in doc.tables:
        if t.header and not any(c.strip() for c in t.header):
            out.append(Finding(t.start, "T1", "S19", "table header is empty", ""))
        if not t.rows:
            out.append(Finding(t.start, "T1", "S19", "empty table (no body rows)", ""))
        for no, cells, raw in t.rows:
            if not any(c.strip() for c in cells):
                out.append(Finding(no, "T1", "S19", "blank table row", clip(raw)))
    return out


def check_f13(doc: Doc) -> List[Finding]:
    """F13: raw HTML tags outside code; no front matter."""
    out = []
    if doc.lines and doc.lines[0].raw.strip() == "---":
        out.append(Finding(1, "T1", "F13", "front matter is not allowed", "---"))
    for ln in doc.lines:
        if ln.kind in ("fence_open", "fence_body", "fence_close", "comment", "blank"):
            continue
        for m in HTML_TAG_RE.finditer(ln.code_free):
            out.append(Finding(ln.no, "T1", "F13", "raw HTML tag outside code", around(ln.code_free, m.start(), m.end())))
    return out


def check_f6(doc: Doc) -> List[Finding]:
    """F6: every fenced block has a language tag."""
    return [
        Finding(ln.no, "T1", "F6", "fenced block without a language tag", clip(ln.raw))
        for ln in doc.lines
        if ln.kind == "fence_open" and not ln.lang
    ]


def check_f5(doc: Doc) -> List[Finding]:
    """F5: never nest lists."""
    out = []
    in_list = False
    for ln in doc.lines:
        if ln.kind == "list":
            if ln.indent >= 2 and in_list:
                out.append(Finding(ln.no, "T1", "F5", "nested list", clip(ln.raw)))
            in_list = True
        elif ln.kind in ("list_cont", "blank"):
            continue
        else:
            in_list = False
    return out


def check_f10(doc: Doc) -> List[Finding]:
    """F10: no bare URLs outside markdown links."""
    out = []
    for ln in doc.lines:
        if ln.kind in ("fence_open", "fence_body", "fence_close", "comment", "blank", "refdef"):
            continue
        text = LINK_RE.sub(lambda m: m.group(1), ln.code_free)
        for m in AUTOLINK_RE.finditer(text):
            out.append(Finding(ln.no, "T1", "F10", "bare URL (autolink); use descriptive anchor text", m.group(0)))
        text = AUTOLINK_RE.sub("", text)
        for m in URL_RE.finditer(text):
            out.append(Finding(ln.no, "T1", "F10", "bare URL; use a markdown link with descriptive anchor text", m.group(0)))
    return out


SOURCES_LINE_RE = re.compile(r"(?:^|[.;:]\s+)(?:Sources?|References?):\s*\[")
PAREN_LINK_RE = re.compile(r"\(\s*\[[^\]]+\]\([^)\s]+\)(?:\s*[,;]\s*\[[^\]]+\]\([^)\s]+\))*\s*\)")


def check_f14(doc: Doc) -> List[Finding]:
    """F14: link sources on the words they support, not in a Sources: line or a bracketed title."""
    out = []
    for ln in doc.lines:
        if ln.kind not in ("prose", "list", "list_cont", "quote", "table_row"):
            continue
        text = ln.code_free
        m = SOURCES_LINE_RE.search(text)
        if m:
            out.append(Finding(ln.no, "T2", "F14", "Sources: list; link each source on the words it supports", clip(text[m.start():])))
        for m in PAREN_LINK_RE.finditer(text):
            out.append(Finding(ln.no, "T2", "F14", "bracketed citation; link the supporting words instead", clip(m.group(0))))
    return out


# ---------------------------------------------------------------------------
# T1 voice checks
# ---------------------------------------------------------------------------


def _word_ban(doc: Doc, regex, rule: str, message: str) -> List[Finding]:
    """Report every regex match in prose units, including table cells."""
    out = []
    for no, text, _, _ in prose_units(doc):
        for m in regex.finditer(text):
            out.append(Finding(no, "T1", rule, "%s: %s" % (message, m.group(0)), around(text, m.start(), m.end())))
    return out


def check_p1(doc: Doc) -> List[Finding]:
    """P1: no capitalized RFC 2119 keywords."""
    return _word_ban(doc, RFC_RE, "P1", "capitalized RFC 2119 keyword; use lowercase or an indicative")


def check_p3(doc: Doc) -> List[Finding]:
    """P3: banned hedges."""
    return _word_ban(doc, HEDGE_RE, "P3", "banned hedge")


def check_p10(doc: Doc) -> List[Finding]:
    """P10: marketing words and contractions."""
    out = _word_ban(doc, MARKETING_RE, "P10", "marketing or intensifier word")
    out += _word_ban(doc, CONTRACTION_RE, "P10", "contraction")
    return out


def check_p8(doc: Doc) -> List[Finding]:
    """P8: no sentence-initial filler."""
    out = []
    for p in doc.paras:
        text = p.text
        for off, sent in split_sentences(text):
            m = FILLER_RE.match(lead_strip(sent))
            if m:
                out.append(Finding(p.line_at(off), "T1", "P8", "sentence-initial filler: %s" % m.group(1), clip(sent, 80)))
    for t in doc.tables:
        for no, cells, _ in t.rows:
            for c in cells:
                for _, sent in split_sentences(c):
                    m = FILLER_RE.match(lead_strip(sent))
                    if m:
                        out.append(Finding(no, "T1", "P8", "sentence-initial filler: %s" % m.group(1), clip(sent, 80)))
    return out


def check_p9(doc: Doc) -> List[Finding]:
    """P9: no questions in prose, headings, or bullets."""
    out = []
    for ln in doc.lines:
        if ln.kind in ("prose", "list", "list_cont", "heading"):
            text = QUOTED_RE.sub('""', ln.text)
            m = QUESTION_RE.search(text)
            if m:
                where = {"heading": "heading", "list": "bullet", "list_cont": "bullet"}.get(ln.kind, "prose")
                out.append(Finding(ln.no, "T1", "P9", "question in %s" % where, around(ln.text, m.start() - 40, m.end())))
    for t in doc.tables:
        if norm(t.h2) == "open questions":
            continue
        for no, cells, _ in t.rows:
            for c in cells[1:]:
                if QUESTION_RE.search(QUOTED_RE.sub('""', c)):
                    out.append(Finding(no, "T1", "P9", "question in a table cell outside the first column", clip(c, 80)))
    return out


def check_p14(doc: Doc) -> List[Finding]:
    """P14: no em dash in prose; no spaced en dash as punctuation."""
    out = []
    for no, text, kind, ln in prose_units(doc):
        if kind == "heading" and (ln.level == 1 or re.match(r"^Appendix\b", ln.text.strip())):
            continue
        if kind == "cell" and text.strip() == "—":
            continue
        for m in EM_DASH_RE.finditer(text):
            out.append(Finding(no, "T1", "P14", "em dash; use a period, semicolon, colon, or parentheses", around(text, m.start(), m.end())))
        for m in SPACED_DASH_RE.finditer(text):
            out.append(Finding(no, "T1", "P14", "spaced dash used as clause punctuation", around(text, m.start(), m.end())))
    return out


def check_f1(doc: Doc) -> List[Finding]:
    """F1: no emoji; check and cross marks only inside table cells."""
    out = []
    for no, text, kind, _ in prose_units(doc):
        for m in EMOJI_RE.finditer(text):
            ch = m.group(0)
            if kind == "cell":
                if ch in ALLOWED_TABLE_MARKS:
                    continue
                if ch == "️" and m.start() > 0 and text[m.start() - 1] in ALLOWED_TABLE_MARKS:
                    continue
            if ch == "️":
                continue
            out.append(Finding(no, "T1", "F1", "emoji", around(text, m.start(), m.end())))
            break
    return out


def check_p5(doc: Doc, doc_type: Optional[str]) -> List[Finding]:
    """P5: never "you"; limit "we" and "I" by doc type."""
    out = _word_ban(doc, YOU_RE, "P5", "second person")
    max_we, we_tier, max_i, i_tier = PERSON_LIMITS.get(doc_type, PERSON_LIMITS[None])
    we_hits: List[Tuple[int, str]] = []
    i_hits: List[Tuple[int, str]] = []
    for no, text, _, _ in prose_units(doc):
        for m in WE_RE.finditer(text):
            we_hits.append((no, around(text, m.start(), m.end())))
        for m in I_RE.finditer(text):
            before = text[: m.start()].split()
            if before and before[-1].lower().strip("*_(") in ROMAN_CONTEXT:
                continue
            i_hits.append((no, around(text, m.start(), m.end())))
    label = doc_type or "untyped"
    if len(we_hits) > max_we:
        no, ex = we_hits[max_we]
        out.append(Finding(no, "T%d" % we_tier, "P5", '"we" used %d times; %s limit is %d' % (len(we_hits), label, max_we), ex))
    if len(i_hits) > max_i:
        no, ex = i_hits[max_i]
        out.append(Finding(no, "T%d" % i_tier, "P5", '"I" used %d times; %s limit is %d' % (len(i_hits), label, max_i), ex))
    return out


def check_o1(doc: Doc) -> List[Finding]:
    """O1: no meta opener in the first body paragraph; no Purpose section."""
    out = []
    banned = {s.lower() for s in META_SECTIONS}
    for h in doc.headings:
        if h.level == 2 and norm(h.text) in banned:
            out.append(Finding(h.no, "T1", "O1", "meta opening section", clip(h.raw)))
    for p in doc.paras:
        if p.kind != "prose" or is_meta_para(p):
            continue
        sents = split_sentences(p.text)
        if sents and META_OPENER_RE.match(lead_strip(sents[0][1])):
            out.append(Finding(p.parts[0][0], "T1", "O1", "meta opener; open with a concrete fact", clip(sents[0][1], 80)))
        break
    return out


# ---------------------------------------------------------------------------
# T1 sourcing checks
# ---------------------------------------------------------------------------


def _open_questions_heading(doc: Doc) -> Optional[Line]:
    for h in doc.headings:
        if h.level == 2 and norm(h.text) == "open questions":
            return h
    return None


def check_e3(doc: Doc) -> List[Finding]:
    """E3: Open Questions table shape, rows, owners, and placement."""
    h = _open_questions_heading(doc)
    if h is None:
        return []
    out = []
    tables = [t for t in doc.tables if t.h2_line == h.no]
    if not tables:
        return [Finding(h.no, "T1", "E3", "Open Questions has no table", clip(h.raw))]
    t = tables[0]
    header = [norm(c) for c in t.header]
    if header != OPEN_QUESTIONS_HEADER:
        out.append(Finding(t.start, "T1", "E3", "Open Questions header must be Question | Why it matters | What would confirm it | Owner", " | ".join(t.header)))
    rows = [r for r in t.rows if any(c.strip() for c in r[1])]
    if not rows:
        out.append(Finding(t.start, "T1", "E3", "Open Questions table has no rows", ""))
    for no, cells, raw in rows:
        for c in cells:
            if re.fullmatch(r"\W*(tbd|tba|todo|\?+)\W*", c.strip(), re.I) or not c.strip():
                out.append(Finding(no, "T1", "E3", "Open Questions cell is empty or TBD", clip(raw)))
                break
    out.extend(_check_oq_placement(doc, h))
    return out


def _check_oq_placement(doc: Doc, oq: Line) -> List[Finding]:
    """E3: Open Questions sits after the body, immediately before References."""
    body_h2: List[Line] = []
    for hd in doc.headings:
        if hd.level == 1 and hd.no != 1:
            break
        if hd.level == 2:
            body_h2.append(hd)
    names = [norm(x.text) for x in body_h2]
    i = next(k for k, x in enumerate(body_h2) if x.no == oq.no)
    after = names[i + 1:]
    if after and after != ["references"]:
        return [Finding(oq.no, "T1", "E3", "Open Questions must be the last body H2, followed only by References", clip(oq.raw))]
    return []


def check_e2(doc: Doc) -> List[Finding]:
    """E2: every `unconfirmed` mention links to #open-questions, which must exist."""
    out = []
    oq = _open_questions_heading(doc)
    mentions: List[Tuple[int, str]] = []
    for p in doc.paras:
        if norm(p.h2) == "open questions":
            continue
        m = UNCONFIRMED_RE.search(p.text)
        if m:
            mentions.append((p.line_at(m.start()), p.text))
            if "](#open-questions)" not in " ".join(p.raw):
                out.append(Finding(p.line_at(m.start()), "T1", "E2", "`unconfirmed` must link to [Open Questions](#open-questions)", around(p.text, m.start(), m.end())))
    for t in doc.tables:
        if norm(t.h2) == "open questions":
            continue
        for no, cells, raw in t.rows:
            if any(UNCONFIRMED_RE.search(c) for c in cells):
                mentions.append((no, raw))
                if "](#open-questions)" not in raw:
                    out.append(Finding(no, "T1", "E2", "`unconfirmed` must link to [Open Questions](#open-questions)", clip(raw)))
    if mentions and oq is None:
        out.append(Finding(mentions[0][0], "T1", "E2", "doc mentions unconfirmed claims but has no ## Open Questions section", clip(mentions[0][1], 80)))
    return out


# ---------------------------------------------------------------------------
# T2 checks
# ---------------------------------------------------------------------------


def _is_enumeration(sent: str) -> bool:
    """P6 exemption for enumerations and conjunctive lists."""
    return sent.count(";") >= 2 or (":" in sent and sent.count(",") >= 3)


def check_p6_p7(doc: Doc) -> List[Finding]:
    """P6 sentence length (max is T1, stats are T2) and P7 paragraph cap."""
    out = []
    lengths: List[int] = []
    for p in doc.paras:
        if is_meta_para(p):
            continue
        sents = split_sentences(p.text)
        if p.kind == "prose" and len(sents) > 7:
            out.append(Finding(p.parts[0][0], "T2", "P7", "paragraph has %d sentences (max 7)" % len(sents), clip(p.text, 80)))
        for off, s in sents:
            n = word_count(s)
            if n == 0:
                continue
            if p.kind == "prose":
                lengths.append(n)
            if n > 40 and not _is_enumeration(s):
                out.append(Finding(p.line_at(off), "T1", "P6", "sentence has %d words (max 40)" % n, clip(s, 80)))
    if len(lengths) >= MIN_SENTENCES_FOR_STATS:
        mean = sum(lengths) / len(lengths)
        srt = sorted(lengths)
        p80 = srt[min(len(srt) - 1, int(round(0.8 * (len(srt) - 1))))]
        if not 12 <= mean <= 22:
            out.append(Finding(1, "T2", "P6", "mean sentence length %.1f words (target 12-22)" % mean, ""))
        if p80 > 28:
            out.append(Finding(1, "T2", "P6", "80th percentile sentence length %d words (target <=28)" % p80, ""))
        total = sum(lengths)
        short = sum(1 for n in lengths if n <= 8)
        if total >= 500 and short < total // 500:
            out.append(Finding(1, "T2", "P6", "%d short sentences (<=8 words) in %d words; want one per 500" % (short, total), ""))
    return out


def check_s16(doc: Doc) -> List[Finding]:
    """S16: tables and code blocks have a prose lead-in; colon lead-ins are followed by a block."""
    out = []
    lines = doc.lines
    section_has_prose: Dict[int, bool] = {}
    for p in doc.paras:
        if p.kind == "prose":
            hl = next(ln.heading_line for ln in lines if ln.no == p.parts[0][0])
            section_has_prose[hl] = True
    for i, ln in enumerate(lines):
        starts_block = ln.kind == "fence_open" or (
            ln.kind in ("table_row", "table_sep") and (i == 0 or lines[i - 1].kind not in ("table_row", "table_sep"))
        )
        if not starts_block:
            continue
        j = i - 1
        while j >= 0 and lines[j].kind in ("blank", "comment"):
            j -= 1
        prev = lines[j] if j >= 0 else None
        what = "code block" if ln.kind == "fence_open" else "table"
        if prev is None or prev.kind in ("table_row", "table_sep", "fence_close", "hr"):
            out.append(Finding(ln.no, "T2", "S16", "%s has no prose lead-in" % what, clip(ln.raw)))
        elif prev.kind == "heading":
            if norm(ln.heading) in LEADIN_EXEMPT or not section_has_prose.get(ln.heading_line):
                continue
            out.append(Finding(ln.no, "T2", "S16", "%s follows a heading with no prose lead-in" % what, clip(ln.raw)))
    for i, ln in enumerate(lines):
        if ln.kind != "prose" or not ln.text.rstrip().endswith(":"):
            continue
        if i + 1 < len(lines) and lines[i + 1].kind == "prose":
            continue  # paragraph continues on the next line
        j = i + 1
        while j < len(lines) and lines[j].kind in ("blank", "comment"):
            j += 1
        if j < len(lines) and lines[j].kind in ("prose", "heading"):
            out.append(Finding(ln.no, "T2", "S16", "colon lead-in is not followed by its block", clip(ln.text, 80)))
    return out


def check_f7(doc: Doc) -> List[Finding]:
    """F7: tables have at most four columns."""
    return [
        Finding(t.start, "T2", "F7", "table has %d columns (max 4)" % len(t.header), " | ".join(t.header))
        for t in doc.tables
        if len(t.header) > 4
    ]


def check_s4(doc: Doc, doc_type: Optional[str]) -> List[Finding]:
    """S4a/S4b/S4c/S4d: required H2s present, in canonical order."""
    if doc_type is None:
        return []
    h2s: List[Line] = []
    for h in doc.headings:
        if h.level == 1 and h.no != 1:
            break
        if h.level == 2:
            h2s.append(h)
    key = doc_type
    if doc_type == "decision":
        key = "decision-option" if any(OPTION_H2_RE.match(h.text.strip()) for h in h2s) else "decision-matrix"
    order = H2_ORDERS[key]
    rule, tier_n = H2_ORDER_RULE[key]
    tier = "T%d" % tier_n
    index = {name.lower(): k for k, (name, _) in enumerate(order)}
    out = []
    seen = set()
    last = -1
    for h in h2s:
        name = "option" if OPTION_H2_RE.match(h.text.strip()) else norm(h.text)
        if name not in index:
            continue
        k = index[name]
        seen.add(name)
        if k < last:
            out.append(Finding(h.no, tier, rule, "H2 out of order for %s" % key, clip(h.raw)))
        last = max(last, k)
    for name, required in order:
        if required and name.lower() not in seen:
            out.append(Finding(1, tier, rule, "missing required H2 for %s: %s" % (key, name), ""))
    if key == "lld" and "scope" in seen:
        scope = next(h for h in h2s if norm(h.text) == "scope")
        if not any(h.level == 3 and norm(h.text) == "out of scope" and h.h2_line == scope.no for h in doc.headings):
            out.append(Finding(scope.no, tier, rule, "Scope must contain ### Out of Scope", clip(scope.raw)))
    return out


# ---------------------------------------------------------------------------
# T4 checks
# ---------------------------------------------------------------------------


def check_curly(doc: Doc) -> List[Finding]:
    """S19 normalization: curly quotes become straight quotes."""
    out = []
    for ln, literal in zip(doc.lines, indented_code([ln.raw for ln in doc.lines])):
        if literal or ln.kind in ("fence_open", "fence_body", "fence_close"):
            continue
        if any(q in ln.raw for q in CURLY_QUOTES):
            out.append(Finding(ln.no, "T4", "S19", "curly quote (auto-fixable with --fix)", clip(ln.raw)))
    return out


def check_p11(doc: Doc) -> List[Finding]:
    """P11: Oxford comma in prose series (report only)."""
    out = []
    for ln in doc.lines:
        if ln.kind in ("prose", "list", "list_cont", "quote"):
            for m in OXFORD_RE.finditer(ln.text):
                out.append(Finding(ln.no, "T4", "P11", "series without an Oxford comma", around(ln.text, m.start(), m.end())))
    return out


def check_f12(doc: Doc) -> List[Finding]:
    """F12: within one table, cells either all end with a period or none do."""
    out = []
    for t in doc.tables:
        cells = [c.strip() for _, row, _ in t.rows for c in row if word_count(c) >= 4]
        with_period = sum(1 for c in cells if c.endswith((".", "?", "!")))
        if 0 < with_period < len(cells):
            out.append(Finding(t.start, "T4", "F12", "mixed trailing periods in table cells (%d of %d sentence cells end with punctuation)" % (with_period, len(cells)), " | ".join(t.header)))
    return out


def heading_case(title: str) -> Optional[str]:
    """Classify a heading as 'title', 'sentence', or None if ambiguous."""
    t = re.sub(r"\[Preferred\]", "", title)
    t = re.sub(r"^(Option|Step|Phase|Appendix)\s+\w+\s*[:.\-]\s*", "", t.strip())
    words = re.findall(r"[A-Za-z][\w'\-]*", t)
    if len(words) < 2:
        return None
    cap = low = 0
    for w in words[1:]:
        base = w.split("-")[0]
        if base.lower() in SMALL_WORDS or (base.isupper() and len(base) > 1) or any(ch.isdigit() for ch in base):
            continue
        if base[0].isupper():
            cap += 1
        else:
            low += 1
    if cap and not low:
        return "title"
    if low and not cap:
        return "sentence"
    return None


def check_s15(doc: Doc) -> List[Finding]:
    """S15: consistent heading case; no trailing punctuation."""
    out = []
    classes: Dict[str, List[Line]] = {"title": [], "sentence": []}
    for h in doc.headings:
        if re.search(r"[.:;!,]$", h.text.strip()):
            out.append(Finding(h.no, "T4", "S15", "heading ends with punctuation", clip(h.raw)))
        c = heading_case(h.text)
        if c:
            classes[c].append(h)
    if classes["title"] and classes["sentence"]:
        minority = "sentence" if len(classes["sentence"]) <= len(classes["title"]) else "title"
        for h in classes[minority]:
            out.append(Finding(h.no, "T4", "S15", "mixed heading case; this heading is %s case" % minority, clip(h.raw)))
    return out


# ---------------------------------------------------------------------------
# Fixer
# ---------------------------------------------------------------------------


def _fix_line(raw: str, table: bool) -> str:
    """Straighten curly quotes and collapse double spaces outside inline code."""
    code = [False] * len(raw)
    for m in INLINE_CODE_RE.finditer(raw):
        for k in range(m.start(), m.end()):
            code[k] = True
    chars = [CURLY_QUOTES.get(ch, ch) if not code[k] else ch for k, ch in enumerate(raw)]
    masked = "".join("x" if code[k] else ch for k, ch in enumerate(chars))
    pattern = r"(?<=[^\s|]) {2,}(?=[^\s|])" if table else r"(?<=\S) {2,}(?=\S)"
    drop = set()
    for m in re.finditer(pattern, masked):
        drop.update(range(m.start() + 1, m.end()))
    return "".join(ch for k, ch in enumerate(chars) if k not in drop)


def indented_code(lines: List[str]) -> List[bool]:
    """Mark lines indented 4+ columns after a blank line. List paragraphs can match too; they're left alone."""
    out: List[bool] = []
    after_blank = True
    for raw in lines:
        if not raw.strip():
            out.append(False)
            after_blank = True
            continue
        code = after_blank and len(raw.expandtabs(4)) - len(raw.expandtabs(4).lstrip()) >= 4
        out.append(code)
        after_blank = code
    return out


def fix_text(text: str) -> Tuple[str, int]:
    """Apply T4 auto-fixes outside fenced and indented code. Returns (new_text, changed_lines)."""
    out = []
    changed = 0
    in_fence = False
    fchar, flen = "", 0
    lines = text.split("\n")
    for raw, literal in zip(lines, indented_code(lines)):
        m = FENCE_RE.match(raw)
        if in_fence:
            if m and m.group(2)[0] == fchar and len(m.group(2)) >= flen and not m.group(3).strip():
                in_fence = False
            out.append(raw)
            continue
        if m:
            in_fence = True
            fchar, flen = m.group(2)[0], len(m.group(2))
            out.append(raw)
            continue
        new = raw if literal else _fix_line(raw, table=raw.lstrip().startswith("|"))
        if new != raw:
            changed += 1
        out.append(new)
    return "\n".join(out), changed


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def lint_text(text: str, path: str = "<doc>", doc_type: Optional[str] = None) -> List[Finding]:
    """Run every check and return findings sorted by line and tier."""
    doc = parse(text, path)
    findings: List[Finding] = []
    for check in (
        check_s1, check_s14, check_s12, check_s19, check_f13, check_f6,
        check_f5, check_f10, check_f14, check_p1, check_p3, check_p10, check_p8,
        check_p9, check_p14, check_f1, check_o1, check_e3, check_e2,
        check_p6_p7, check_s16, check_f7, check_curly, check_p11,
        check_f12, check_s15,
    ):
        findings.extend(check(doc))
    findings.extend(check_p5(doc, doc_type))
    findings.extend(check_s4(doc, doc_type))
    findings.sort(key=lambda f: (f.line, f.tier, f.rule))
    return findings


def format_finding(path: str, f: Finding) -> str:
    """Render a finding as one text line."""
    return "%s:%d: [%s %s] %s | %s" % (path, f.line, f.tier, f.rule, f.message, f.excerpt)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point."""
    ap = argparse.ArgumentParser(description="Mechanical linter for /write docs.")
    ap.add_argument("doc")
    ap.add_argument("--type", choices=["lld", "hld", "decision", "product"], dest="doc_type")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fix", action="store_true", help="auto-fix T4 nits in place")
    args = ap.parse_args(argv)

    with open(args.doc, encoding="utf-8") as fh:
        text = fh.read()
    if args.fix:
        new, changed = fix_text(text)
        if new != text:
            with open(args.doc, "w", encoding="utf-8") as fh:
                fh.write(new)
            text = new
        print("fixed %d line(s)" % changed, file=sys.stderr)

    findings = lint_text(text, args.doc, args.doc_type)
    if args.json:
        print(json.dumps([asdict(f) for f in findings], indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print(format_finding(args.doc, f))
    return 1 if any(f.tier == "T1" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
