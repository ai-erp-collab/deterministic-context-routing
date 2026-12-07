"""Line grammar of always-read files (spec section 1): one closed list of line kinds per file type."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

from . import alwaysread
from .alwaysread import BLOCK_BEGIN, BLOCK_END, HEALTH, STOP_MARKER

REASONS = ("long-line", "no-link", "paragraph", "history", "symptom-block", "duplicate", "not-pointer",
           "pointer-first", "session-heading")

LIST_LINE = re.compile(r"^(?P<indent>[ \t]*)(?:[-*+]|\d+[.)])[ \t]+\S")
_HEADING = re.compile(r"^(#{1,6})[ \t]+\S")
_DATE_START = re.compile(r"^\d{4}-\d{2}-\d{2}\b")
_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+")
_SYMPTOM = re.compile(r"\*\*\s*(symptom|cause|required handling|verification|resolution|workaround|fix)\s*:?\s*\*\*",
                      re.IGNORECASE)
_LINK_LINE = re.compile(r"^[-*+][ \t]+\[[^\]]+\]\([^)\s]+\):[ \t]+\S")
_TICK_LINE = re.compile(r"^[-*+][ \t]+`[^`]+`:[ \t]+\S")
_GROUP_LINK = re.compile(r"^##[ \t]+.*\(\[[^\]]+\]\([^)\s]+\)\)[ \t]*$")
_FRONT = re.compile(r"^[A-Za-z][\w-]*:[ \t]+\S")
_MODULE_POINTER = re.compile(r"^[-*+][ \t]+Read[ \t]+`?(?:\.\./)+AGENTS\.md`?[ \t]+first\.?[ \t]*$", re.IGNORECASE)
_RULE_POINTER = re.compile(r"^(?:(?:[-*+][ \t]+)?Read[ \t]+`?(?:\.\./)*AGENTS\.md`?[ \t]+first\.?|@(?:\.\./)*AGENTS\.md)[ \t]*$",
                           re.IGNORECASE)
_HARNESS_ONLY = re.compile(r"^##[ \t]+\S+-only[ \t]*$", re.IGNORECASE)
_SESSION_HEADING = re.compile(r"^##[ \t]+(?:\d{4}-\d{2}-\d{2}|YYYY-MM-DD)[ \t]+-[ \t]+\S")

_DEDUPE_KINDS = ("agents-root", "agents-module", "known-issues", "index")
_HISTORY_KINDS = _DEDUPE_KINDS


@dataclass
class Violation:
    line: int
    start: int
    end: int
    text: str
    reason: str


def _fold(line: str) -> str:
    """Comparable form of a rule line: no list marker or markup, casefolded, single spaces, no final dot."""
    s = _MARKER.sub("", line.strip().lstrip("﻿"), count=1)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"\s+", " ", s).strip().casefold()
    return s.rstrip(".").strip()


def is_history(line: str, patterns: List[str]) -> bool:
    body = _MARKER.sub("", line.strip().lstrip("﻿"), count=1).replace("**", "").strip()
    if _DATE_START.match(body):
        return True
    return any(re.search(p, body, re.IGNORECASE) for p in patterns or [])


def _lines(text: str):
    """(1-based number, start offset, end offset incl. newline, line without newline)."""
    pos = 0
    for n, raw in enumerate(text.splitlines(True), 1):
        yield n, pos, pos + len(raw), raw.rstrip("\r\n")
        pos += len(raw)


def check_text(kind: str, text: str, max_line: int, history_patterns: List[str]) -> List[Violation]:
    if kind in ("rule-file",):
        return _rule_file(text)
    if kind in ("session-root", "session-module"):
        return _session(text, max_line)
    if kind not in ("agents-root", "agents-module", "known-issues", "index", "modules"):
        return []
    out: List[Violation] = []
    seen = set()
    in_block = in_health = in_comment = False
    seen_h1 = seen_h2 = False
    group_link = False
    preamble_done = False  # known-issues: one paragraph after the H1
    in_para = False
    first_rule = kind == "agents-module"
    for n, start, end, ln in _lines(text):
        line = ln.lstrip("﻿") if n == 1 else ln
        bare = line.strip()

        def add(reason: str) -> None:
            out.append(Violation(n, start, end, ln, reason))

        if in_block:
            if bare == BLOCK_END:
                in_block = False
            continue
        if bare == BLOCK_BEGIN:
            in_block = True
            continue
        if in_comment:
            if "-->" in bare:
                in_comment = False
            continue
        if bare.startswith("<!--"):
            in_comment = "-->" not in bare
            continue
        if in_health:
            if not line.startswith("#") and alwaysread.in_health_body(line):
                continue
            in_health = False
        if line == HEALTH:
            in_health = True
            continue
        if not bare:
            if in_para:
                in_para = False
                if seen_h1 or kind != "known-issues":
                    preamble_done = True
            continue
        if kind == "modules":
            if LIST_LINE.match(line) and len(line) > max_line:
                add("long-line")
            continue
        h = _HEADING.match(line)
        if h:
            in_para = False
            level = len(h.group(1))
            if level == 1:
                seen_h1 = True
            elif level == 2:
                seen_h2 = True
                preamble_done = True
                group_link = bool(_GROUP_LINK.match(line))
            elif kind in ("known-issues", "index"):
                add("paragraph")
            continue
        lm = LIST_LINE.match(line)
        if not lm:
            if kind == "index" and not seen_h2 and (_FRONT.match(line) or bare == "---"):
                continue
            if kind == "known-issues" and not seen_h2 and not preamble_done:
                in_para = True
                continue
            in_para = True
            add("paragraph")
            continue
        in_para = False
        preamble_done = True
        indent = lm.group("indent").replace("\t", "  ")  # one tab = one nesting level
        if kind in _DEDUPE_KINDS:
            key = _fold(line)
            if key in seen:
                add("duplicate")
                continue
            seen.add(key)
        if kind in _HISTORY_KINDS and is_history(line, history_patterns):
            add("history")
            continue
        if _SYMPTOM.search(line):
            add("symptom-block")
            continue
        if len(line) > max_line:
            add("long-line")
            continue
        if kind in ("agents-root", "agents-module"):
            if len(indent) > 3:
                add("paragraph")
                continue
            if first_rule and not indent:
                first_rule = False
                if not _MODULE_POINTER.match(line.strip()):
                    add("pointer-first")
            continue
        if indent:
            add("paragraph")
            continue
        if kind == "known-issues":
            if _LINK_LINE.match(line) or group_link:
                continue
            add("no-link")
            continue
        if kind == "index":
            if _LINK_LINE.match(line) or _TICK_LINE.match(line):
                continue
            add("no-link")
    return out


def _rule_file(text: str) -> List[Violation]:
    out: List[Violation] = []
    pointer = lead_in = in_only = in_comment = False
    for n, start, end, ln in _lines(text):
        line = ln.lstrip("﻿") if n == 1 else ln
        bare = line.strip()
        if in_comment:
            if "-->" in bare:
                in_comment = False
            continue
        if not bare:
            continue
        if bare.startswith("<!--"):
            in_comment = "-->" not in bare
            continue
        if line.startswith("## ") or line.startswith("# "):
            if _HARNESS_ONLY.match(line):
                in_only = True
                continue
            in_only = False
            if line.startswith("# ") and not pointer and not lead_in:
                continue
            out.append(Violation(n, start, end, ln, "not-pointer"))
            continue
        if in_only:
            continue
        if not pointer and _RULE_POINTER.match(bare):
            pointer = True
            continue
        if not pointer and not lead_in and "AGENTS.md" in bare and not LIST_LINE.match(line):
            lead_in = True
            continue
        out.append(Violation(n, start, end, ln, "not-pointer"))
    return out


def _session(text: str, max_line: int) -> List[Violation]:
    out: List[Violation] = []
    heading_seen = False
    for n, start, end, ln in _lines(text):
        line = ln.lstrip("﻿") if n == 1 else ln
        bare = line.strip()
        if bare == STOP_MARKER:
            break
        if not bare or bare.startswith("<!--"):
            continue
        if line.startswith("#"):
            if _SESSION_HEADING.match(line):
                if heading_seen:
                    break  # no marker after the latest entry (check 5): it ends at the next entry
                heading_seen = True
                continue
            heading_seen = True
            out.append(Violation(n, start, end, ln, "session-heading"))
            continue
        if not heading_seen:
            heading_seen = True
            out.append(Violation(n, start, end, ln, "session-heading"))
            continue
        if not LIST_LINE.match(line):
            out.append(Violation(n, start, end, ln, "paragraph"))
            continue
        if len(line) > max_line:
            out.append(Violation(n, start, end, ln, "long-line"))
    return out
