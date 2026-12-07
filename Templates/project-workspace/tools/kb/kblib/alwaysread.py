"""Always-read files: token estimate, measured text, per-module manifest (spec section 2)."""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

ROOT_RULE_BUDGET = 100
STOP_MARKER = "<!-- AGENT-SESSION-STOP -->"
BLOCK_BEGIN = "<!-- kb:begin -->"
BLOCK_END = "<!-- kb:end -->"
HEALTH = "## Workspace Health"
WIKI_PREFIX = "knowledge-base/modules/<module>/"
MODULE_PREFIX = "<module>/"

KINDS = ("agents-root", "agents-module", "known-issues", "index", "modules", "rule-file",
         "session-root", "session-module", "other")


def in_health_body(line: str) -> bool:
    """A line of the tool-written `## Workspace Health` section after its heading: blank, the
    `- Workspace health:` bullet, or that bullet's indented continuation. Anything else ends it."""
    line = line.rstrip("\r\n").lstrip("﻿")
    return not line.strip() or line[:1] in (" ", "\t") or line.startswith("- Workspace health:")


@dataclass
class ManifestEntry:
    rel: str
    part: str
    budget: int
    kind: str
    module: Optional[str]


def estimate_tokens(text: str) -> int:
    """ceil(ascii_chars / 4 + other_chars / 2.5), computed in integers."""
    ascii_n = sum(1 for ch in text if ord(ch) < 128)
    other_n = len(text) - ascii_n
    return -(-(5 * ascii_n + 8 * other_n) // 20)


def measured_text(text: str, part: str = "file") -> str:
    """Text as charged at start: no BOM, no kb block, no health section; part 'latest' stops at the marker."""
    if text.startswith("﻿"):
        text = text[1:]
    out: List[str] = []
    in_block = in_health = False
    for ln in text.splitlines(True):
        bare = ln.strip()
        if part == "latest" and bare == STOP_MARKER:
            break
        if in_block:
            if bare == BLOCK_END:
                in_block = False
            continue
        if bare == BLOCK_BEGIN:
            in_block = True
            out.append("\n")
            continue
        if in_health:
            if not ln.startswith("#") and in_health_body(ln):
                continue
            in_health = False
        if ln.rstrip("\r\n") == HEALTH:
            in_health = True
            continue
        out.append(ln)
    return "".join(out)


_LIST = r"(?:[-*+]|\d+[.)])\s+"
_READ_RE = re.compile(r"^\s*(?:" + _LIST + r")?(?:\*\*)?(Read\b|Before\b[^`]*?,\s*read\b)(.*)$", re.IGNORECASE)
_TICK_RE = re.compile(r"`([^`\n]+)`")


def _is_path(token: str) -> bool:
    t = token.strip()
    if not t or any(c.isspace() for c in t) or "<" in t or ">" in t:
        return False
    return "/" in t or bool(re.search(r"\.[A-Za-z0-9]{1,6}$", t))


def _resolve(base_rel: str, p: str) -> str:
    p = p.replace("\\", "/").lstrip("/")
    while p.startswith("./"):
        p = p[2:]
    joined = posixpath.normpath(posixpath.join(base_rel.strip("/"), p)) if base_rel.strip("/") else posixpath.normpath(p)
    return joined


def _has_condition(text: str, words: List[str]) -> bool:
    low = text.lower()
    return any(re.search(r"(?<!\w)" + re.escape(w.lower()) + r"(?!\w)", low) for w in words)


DEFAULT_CONDITION_WORDS = ["when", "if", "before changing", "before editing", "only"]


def read_instructions(text: str, base_rel: str, condition_words: Optional[List[str]] = None) -> List[Tuple[str, bool]]:
    """(workspace-relative path, conditional) for every backticked path of each read rule line."""
    words = DEFAULT_CONDITION_WORDS if condition_words is None else condition_words
    out: List[Tuple[str, bool]] = []
    for ln in text.splitlines():
        m = _READ_RE.match(ln)
        if not m:
            continue
        lead, rest = m.group(1), m.group(2)
        ticks = [t for t in _TICK_RE.finditer(rest) if _is_path(t.group(1))]
        if not ticks:
            continue
        after = rest[ticks[-1].end():]
        conditional = _has_condition(after, words)
        if lead.lower().startswith("before"):
            conditional = conditional or _has_condition(lead, words)
        for t in ticks:
            out.append((_resolve(base_rel, t.group(1)), conditional))
    return out


def _cfg(ws) -> dict:
    return ws.config.get("always_read") or {}


def _norm(p: str) -> str:
    p = (p or "").replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.strip("/")


def _usable(p: str) -> bool:
    return bool(p) and "<" not in p and ">" not in p


def _split_key(key: str) -> Tuple[str, str]:
    if "#" in key:
        rel, part = key.split("#", 1)
        return rel, part or "file"
    return key, "file"


def _module_rel(m, key_rel: str) -> Optional[str]:
    if key_rel.startswith(WIKI_PREFIX):
        base = _norm(m.wiki)
        rest = key_rel[len(WIKI_PREFIX):]
    elif key_rel.startswith(MODULE_PREFIX):
        base = _norm(m.path)
        rest = key_rel[len(MODULE_PREFIX):]
    else:
        return None
    if not _usable(base):
        return None
    return base + "/" + rest


def _module_dirs(ws) -> List[Tuple[object, str, str]]:
    return [(m, _norm(m.path), _norm(m.wiki)) for m in ws.modules]


def kind_of(ws, rel: str) -> Optional[str]:
    """Grammar kind of a workspace path, or None when it is not a regulated always-read file."""
    rel = _norm(rel)
    rule_files = list(_cfg(ws).get("rule_files") or [])
    name = posixpath.basename(rel)
    folder = posixpath.dirname(rel)
    if rel == "AGENTS.md":
        return "agents-root"
    if rel == "known_issues.md":
        return "known-issues"
    if rel == "modules.md":
        return "modules"
    if rel == "session_state.md":
        return "session-root"
    if folder == "" and name in rule_files:
        return "rule-file"
    for _m, path, wiki in _module_dirs(ws):
        if _usable(path) and folder == path:
            if name == "AGENTS.md":
                return "agents-module"
            if name == "session_state.md":
                return "session-module"
            if name in rule_files:
                return "rule-file"
        if _usable(wiki) and folder == wiki:
            if name == "INDEX.md":
                return "index"
            if name == "known-issues.md":
                return "known-issues"
    return None


def _entry(ws, rel: str, part: str, budget: int, module: Optional[str]) -> ManifestEntry:
    return ManifestEntry(rel=rel, part=part, budget=int(budget or 0), kind=kind_of(ws, rel) or "other", module=module)


def _exists(ws, rel: str) -> bool:
    return (ws.root / rel).is_file()


def _instructions(ws, agents_rel: str, base_rel: str) -> List[Tuple[str, bool]]:
    p = ws.root / agents_rel
    if not p.is_file():
        return []
    text = p.read_bytes().decode("utf-8", errors="replace")
    words = _cfg(ws).get("condition_words")
    local = read_instructions(text, base_rel, words)
    # a module file may also write root-relative paths: fall back to them when the local one is absent
    rooted = read_instructions(text, "", words) if base_rel else local
    out = []
    for (rel, cond), (alt, _c) in zip(local, rooted):
        if not _exists(ws, rel) and _exists(ws, alt):
            rel = alt
        out.append((rel, cond))
    return out


def _apply(ws, defaults: List[ManifestEntry], instr: List[Tuple[str, bool]], module: Optional[str]) -> List[ManifestEntry]:
    """Drop defaults named only conditionally; add other files named unconditionally (budget 0)."""
    named: Dict[str, bool] = {}
    for rel, cond in instr:
        named[rel] = named.get(rel, False) or not cond
    out = [e for e in defaults if named.get(e.rel, True)]
    have = {e.rel for e in out} | {e.rel for e in defaults}
    for rel, uncond in named.items():
        if uncond and rel not in have and _usable(rel) and _exists(ws, rel):
            out.append(_entry(ws, rel, "file", 0, module))
            have.add(rel)
    return out


def _files_cfg(ws) -> Dict[str, int]:
    return dict(_cfg(ws).get("files") or {})


def _root_defaults(ws) -> List[ManifestEntry]:
    out = []
    for key, budget in _files_cfg(ws).items():
        rel, part = _split_key(key)
        if "<module>" in rel or not _exists(ws, rel):
            continue
        out.append(_entry(ws, rel, part, budget, None))
    for name in _cfg(ws).get("rule_files") or []:
        if _exists(ws, name):
            out.append(_entry(ws, name, "file", ROOT_RULE_BUDGET, None))
    return out


def root_manifest(ws) -> List[ManifestEntry]:
    defaults = _root_defaults(ws)
    return _dedupe(_apply(ws, defaults, _instructions(ws, "AGENTS.md", ""), None))


def _dedupe(entries: List[ManifestEntry]) -> List[ManifestEntry]:
    seen = set()
    out = []
    for e in entries:
        k = (e.rel, e.part)
        if k in seen:
            continue
        seen.add(k)
        out.append(e)
    return out


def _module_defaults(ws, m) -> List[ManifestEntry]:
    out = []
    for key, budget in _files_cfg(ws).items():
        krel, part = _split_key(key)
        if "<module>" not in krel:
            continue
        rel = _module_rel(m, krel)
        if rel and _exists(ws, rel):
            out.append(_entry(ws, rel, part, budget, m.name))
    path = _norm(m.path)
    if _usable(path):
        for name in _cfg(ws).get("rule_files") or []:
            rel = path + "/" + name
            if _exists(ws, rel):
                out.append(_entry(ws, rel, "file", ROOT_RULE_BUDGET, m.name))
    return out


def manifest(ws) -> Dict[str, List[ManifestEntry]]:
    """Per module: the root entries, then that module's entries, as read at start."""
    root_defaults = _root_defaults(ws)
    root_instr = _instructions(ws, "AGENTS.md", "")
    out: Dict[str, List[ManifestEntry]] = {}
    for m in ws.modules:
        path = _norm(m.path)
        mod_instr = _instructions(ws, path + "/AGENTS.md", path) if _usable(path) else []
        instr = root_instr + mod_instr
        root_part = _apply(ws, root_defaults, root_instr, None)
        mod_defaults = _module_defaults(ws, m)
        mod_part = _apply(ws, mod_defaults, instr, m.name)
        # files a module instruction adds that live outside the module stay attributed to it
        out[m.name] = _dedupe(root_part + [e for e in mod_part if e.rel not in {r.rel for r in root_part}])
    return out
