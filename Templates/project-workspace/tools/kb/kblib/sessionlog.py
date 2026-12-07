"""Session log entries; check 21 (work in one module logged in root session_state.md)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

from . import alwaysread, grammar
from .checks import read_page, register_check
from .issues import Issue, Scope

_HEAD = re.compile(r"^##[ \t]+(\d{4}-\d{2}-\d{2}|YYYY-MM-DD)[ \t]+-[ \t]+(.*?)\s*$")
_LAST = re.compile(r"^\s*[-*+]\s+(?:\*\*)?Last active module(?:\*\*)?\s*:", re.IGNORECASE)
_TICK = re.compile(r"`([^`\n]+)`")
_UPPER = re.compile(r"(?<!\w)[A-Z][A-Z0-9_]{2,}(?!\w)")


@dataclass
class Entry:
    date: str
    title: str
    start: int
    end: int
    lines: List[Tuple[int, int, str]] = field(default_factory=list)


def entries(text: str) -> List[Entry]:
    """Entries in file order (newest first by convention), one per stop marker."""
    out: List[Entry] = []
    cur: Optional[Entry] = None
    seg_start = 0
    for _n, start, end, ln in grammar._lines(text):
        line = ln.lstrip("﻿")
        if line.strip() == alwaysread.STOP_MARKER:
            if cur is not None:
                cur.end = end
                out.append(cur)
            cur = None
            seg_start = end
            continue
        m = _HEAD.match(line)
        if m and cur is None:
            cur = Entry(m.group(1), m.group(2), seg_start, end)
            continue
        if cur is not None and grammar.LIST_LINE.match(line):
            cur.lines.append((start, end, ln))
    return out


def _names(ws) -> List[Tuple[str, str]]:
    rows = []
    for m in ws.modules:
        for n in [m.name] + list(m.aliases):
            if n:
                rows.append((n, m.name))
    rows.sort(key=lambda r: len(r[0]), reverse=True)
    return rows


def one_module(title: str, ws) -> Optional[str]:
    """Module name when the title starts with a module name or alias followed by ':' or a space."""
    t = title.strip()
    for alias, name in _names(ws):
        head = t[:len(alias)]
        same = head.lower() == alias.lower() if len(alias) >= 3 else head == alias
        if same and len(t) > len(alias) and t[len(alias)] in (":", " "):
            return name
    return None


def identifiers(text: str) -> Set[str]:
    """Backticked tokens and upper-case identifiers: what a removal must not lose."""
    return set(_TICK.findall(text)) | set(_UPPER.findall(_TICK.sub(" ", text)))


def module_log(ws, name: str) -> Optional[str]:
    for m in ws.modules:
        if m.name == name and alwaysread._usable(alwaysread._norm(m.path)):
            return alwaysread._norm(m.path) + "/session_state.md"
    return None


def extra_lines(entry: Entry) -> List[Tuple[int, int, str]]:
    return [row for row in entry.lines if not _LAST.match(row[2])]


def check_root_log(ws, scope: Scope) -> List[Issue]:
    if not scope.includes("session_state.md"):
        return []
    text = read_page(ws, "session_state.md")
    if not text:
        return []
    es = entries(text)
    if not es:
        return []
    latest = es[0]
    module = one_module(latest.title, ws)
    if module is None:
        return []
    extra = extra_lines(latest)
    if not extra:
        return []
    target = module_log(ws, module) or "the module session_state.md"
    subject = "one-module entry %s" % grammar._fold(latest.title)[:60]
    return [Issue(21, "session_state.md", subject, "blocking", module,
                  "latest root entry `%s` is work in module %s but holds %d detail line%s"
                  % (latest.title, module, len(extra), "" if len(extra) == 1 else "s"),
                  "module work in root session state: keep only the heading and `Last active module`; "
                  "details belong in `%s` (`kb budget plan` proposes the removal)" % target)]


register_check(21, check_root_log)
