"""Check 20: duplicate instructions across root AGENTS.md, module AGENTS.md and workspace skills."""
from __future__ import annotations

import posixpath
import re
from typing import Dict, List, Optional, Set, Tuple

from . import alwaysread, grammar
from .checks import read_page, register_check
from .issues import Issue, Scope

SHIPPED_SKILL_PREFIXES = (".agents/skills/kb/",)  # tool-owned: kb upgrade replaces them

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "onto", "are", "was", "were", "has", "have",
    "not", "but", "its", "it's", "you", "your", "all", "any", "each", "every", "only", "then", "than", "when",
    "before", "after", "about", "use", "via", "per", "one", "own", "same", "also", "there", "their", "them",
    "they", "what", "which", "who", "how", "why", "can", "may", "must", "should", "will", "out", "off", "too",
}

_TICK = re.compile(r"`([^`\n]+)`")
_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
_MODULE_WORDS = re.compile(r"(?<![\w-])(?:(?:this|active)\s+)?module(?![\w-])", re.IGNORECASE)
_WORD = re.compile(r"\w+")
_NUMBERED = re.compile(r"^\s*\d+[.)]\s")
_SLOT = "\x00%d\x00"


def _mask_names(text: str, names: List[str]) -> str:
    for name in sorted({n for n in names if n}, key=len, reverse=True):
        if len(name) >= 3:
            text = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", " ", text, flags=re.IGNORECASE)
        elif not name.islower():
            text = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", " ", text)
    return text


def _finish(text: str, paths: List[str], names: List[str]) -> str:
    text = _mask_names(text, names)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = _MODULE_WORDS.sub(" ", text)
    for i, p in enumerate(paths):
        text = text.replace(_SLOT % i, p)
    text = re.sub(r"\s+", " ", text).strip().casefold()
    text = re.sub(r"\s+([,.;:])", r"\1", text)
    return text.rstrip(".:;,").strip()


def normalize_rule(line: str, base_rel: str, module_names: List[str]) -> List[str]:
    """One comparable string per file named in a multi-path read line, else a one-element list."""
    body = grammar._MARKER.sub("", line.strip().lstrip("﻿"), count=1)
    spans: List[Tuple[int, int, str]] = []
    for m in _LINK.finditer(body):
        target = m.group(2)
        if "://" in target or target.startswith("#"):
            continue
        spans.append((m.start(), m.end(), alwaysread._resolve(base_rel, target.split("#", 1)[0])))
    taken = [(s, e) for s, e, _p in spans]
    ticks = []
    for m in _TICK.finditer(body):
        if any(s <= m.start() < e for s, e in taken):
            continue
        if alwaysread._is_path(m.group(1)):
            p = alwaysread._resolve(base_rel, m.group(1))
            spans.append((m.start(), m.end(), p))
            ticks.append((m.start(), m.end(), p))
    spans.sort()

    def render(selected: List[Tuple[int, int, str]], cut: Optional[Tuple[int, int, int]] = None) -> str:
        out, pos, paths = [], 0, []
        items = selected
        if cut is not None:
            first, last, keep = cut
            items = [x for x in selected if x[0] < first or x[1] > last] + [(first, last, keep)]
            items.sort()
        for s, e, p in items:
            if isinstance(p, int):
                out.append(body[pos:s] + _SLOT % len(paths))
                paths.append(ticks[p][2])
            else:
                out.append(body[pos:s] + _SLOT % len(paths))
                paths.append(p)
            pos = e
        out.append(body[pos:])
        return _finish("".join(out), paths, module_names)

    if len(ticks) >= 2 and alwaysread._READ_RE.match(line.strip()):
        first, last = ticks[0][0], ticks[-1][1]
        return [render(spans, (first, last, i)) for i in range(len(ticks))]
    return [render(spans)]


def _tokens(text: str) -> Set[str]:
    return {t for t in _WORD.findall(text.casefold()) if len(t) > 2 and t not in STOP_WORDS}


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def rule_lines(text: str, include_block: bool = True):
    """(start, end, line, indent, numbered, has_children) for each list line outside code, comments, health."""
    rows = []
    in_code = in_health = in_block = in_front = False
    all_lines = list(grammar._lines(text))
    for idx, (n, start, end, ln) in enumerate(all_lines):
        line = ln.lstrip("﻿") if n == 1 else ln
        bare = line.strip()
        if n == 1 and bare == "---":
            in_front = True
            continue
        if in_front:
            if bare == "---":
                in_front = False
            continue
        if bare.startswith("```") or bare.startswith("~~~"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if bare == alwaysread.BLOCK_BEGIN:
            in_block = True
            continue
        if bare == alwaysread.BLOCK_END:
            in_block = False
            continue
        if in_block and not include_block:
            continue
        if in_health:
            if not line.startswith("#") and alwaysread.in_health_body(line):
                continue
            in_health = False
        if line == alwaysread.HEALTH:
            in_health = True
            continue
        lm = grammar.LIST_LINE.match(line)
        if not lm:
            continue
        indent = lm.group("indent")
        nxt = all_lines[idx + 1][3] if idx + 1 < len(all_lines) else ""
        nm = grammar.LIST_LINE.match(nxt)
        has_children = bool(nm and len(nm.group("indent")) > len(indent))
        rows.append((start, end, ln, indent, bool(_NUMBERED.match(line)), has_children))
    return rows


def _is_pointer(line: str) -> bool:
    bare = line.strip()
    return bool(grammar._MODULE_POINTER.match(bare) or grammar._RULE_POINTER.match(grammar._MARKER.sub("", bare, count=1)))


def _subject(used: Dict[Tuple[str, str], int], rel: str, subject: str) -> str:
    k = (rel, subject)
    used[k] = used.get(k, 0) + 1
    return subject if used[k] == 1 else "%s (%d)" % (subject, used[k])


def skill_files(ws) -> List[str]:
    out = []
    for root in (ws.config.get("always_read") or {}).get("skill_roots") or []:
        base = ws.root / root
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            rel = p.relative_to(ws.root).as_posix()
            if rel.startswith(SHIPPED_SKILL_PREFIXES):
                continue
            inner = rel[len(root.rstrip("/")) + 1:].split("/")
            if (len(inner) == 2 and inner[1] == "SKILL.md") or (len(inner) == 3 and inner[1] == "references"):
                out.append(rel)
    return out


def check_duplicates_rules(ws, scope: Scope) -> List[Issue]:
    cfg = ws.config.get("always_read") or {}
    threshold = float(cfg.get("similar_threshold") or 0)
    hoist_n = int(cfg.get("hoist_threshold") or 0)
    root_text = read_page(ws, "AGENTS.md") or ""
    root: Dict[str, str] = {}
    for _s, _e, ln, _i, _n, _c in rule_lines(root_text):
        if _is_pointer(ln):
            continue
        for norm in normalize_rule(ln, "", []):
            if norm:
                root.setdefault(norm, ln.strip())
    out: List[Issue] = []
    used: Dict[Tuple[str, str], int] = {}
    hoist: Dict[str, List[str]] = {}

    def compare(rel: str, base_rel: str, names: List[str], module: str, skill: bool) -> None:
        text = read_page(ws, rel)
        if text is None:
            return
        for start, end, ln, indent, numbered, children in rule_lines(text, include_block=False):
            if _is_pointer(ln):
                continue
            norms = [n for n in normalize_rule(ln, base_rel, names) if n]
            if not norms:
                continue
            # template "Example: ..." lines are placeholders to replace, not a shared rule to hoist
            if not skill and len(norms) == 1 and not indent and not norms[0].startswith("example:"):
                hoist.setdefault(norms[0], []).append(rel)
            if not scope.includes(rel):
                continue
            hits = [n for n in norms if n in root]
            shown = ln.strip()
            if hits and len(hits) == len(norms):
                removable = not indent and not children and not (skill and numbered)
                fix = ({"kind": "remove_line", "safe": True, "file": rel, "start": start, "end": end,
                        "old": text[start:end]} if removable else None)
                out.append(Issue(20, rel, _subject(used, rel, "duplicate %s" % norms[0][:60]), "blocking", module,
                                 "`%s` repeats root `AGENTS.md` (`%s`): `%s`" % (rel, root[hits[0]], shown[:160]),
                                 "delete the copy; root `AGENTS.md` is read first" if fix else
                                 "delete the copy by hand (it is a numbered or nested step)", fix))
            elif hits:
                out.append(Issue(20, rel, _subject(used, rel, "duplicate %s" % norms[0][:60]), "blocking", module,
                                 "`%s` names files root `AGENTS.md` already makes read (%s): `%s`"
                                 % (rel, ", ".join("`%s`" % root[h] for h in hits), shown[:160]),
                                 "drop the repeated paths from this line and keep the rest"))
            elif threshold > 0:
                best, best_root = 0.0, None
                for rn, rl in root.items():
                    s = similarity(norms[0], rn)
                    if s > best:
                        best, best_root = s, rl
                if best_root is not None and best >= threshold:
                    out.append(Issue(20, rel, _subject(used, rel, "similar %s" % norms[0][:60]), "minor", module,
                                     "`%s`: `%s` is similar to root `AGENTS.md`: `%s`" % (rel, shown[:160], best_root[:160]),
                                     "keep one wording: delete the copy or state what differs"))

    for m in ws.modules:
        path = alwaysread._norm(m.path)
        if not alwaysread._usable(path):
            continue
        rel = path + "/AGENTS.md"
        if (ws.root / rel).is_file():
            compare(rel, path, [m.name] + list(m.aliases), m.name, False)
    for rel in skill_files(ws):
        compare(rel, "", [], "", True)
    if hoist_n > 0 and scope.includes("AGENTS.md"):
        for norm, files in sorted(hoist.items()):
            files = sorted(set(files))
            if len(files) >= hoist_n and norm not in root:
                out.append(Issue(20, "AGENTS.md", _subject(used, "AGENTS.md", "hoist %s" % norm[:60]), "minor", "",
                                 "the same rule in %d modules (%s): `%s`" % (len(files), ", ".join(files), norm[:160]),
                                 "put it once in root `AGENTS.md` and delete the copies"))
    return out


register_check(20, check_duplicates_rules)


# --- check 22: legacy rule text -------------------------------------------------

LEGACY_ASSET = alwaysread.__file__.replace("\\", "/").rsplit("/kblib/", 1)[0] + "/assets/legacy-rules.json"
_ROOT_PATH = re.compile(r"`@/([^`\n]*)`")


def legacy_rules() -> List[dict]:
    import json

    with open(LEGACY_ASSET, encoding="utf-8") as fh:
        rows = json.load(fh)
    return [r for r in rows if r.get("match") and r.get("replace")]


def render_replacement(replace: str, base_rel: str) -> str:
    """`@/path` is workspace-relative: written relative to the file's folder."""
    def sub(m):
        target = m.group(1) or "."
        if not base_rel:
            return "`%s`" % m.group(1)
        rel = posixpath.relpath(target, base_rel.strip("/"))
        if m.group(1).endswith("/") and not rel.endswith("/"):
            rel += "/"
        return "`%s`" % rel
    return _ROOT_PATH.sub(sub, replace)


def _rule_targets(ws) -> List[Tuple[str, str, List[str], str]]:
    """(rel, base folder, module names, module) for every AGENTS.md and rule file."""
    out = [("AGENTS.md", "", [], "")]
    names = list((ws.config.get("always_read") or {}).get("rule_files") or [])
    out += [(n, "", [], "") for n in names]
    for m in ws.modules:
        path = alwaysread._norm(m.path)
        if not alwaysread._usable(path):
            continue
        for n in ["AGENTS.md"] + names:
            out.append((path + "/" + n, path, [m.name] + list(m.aliases), m.name))
    return [row for row in out if (ws.root / row[0]).is_file()]


def check_legacy(ws, scope: Scope) -> List[Issue]:
    table = [(normalize_rule(r["match"], "", [])[0], r["replace"]) for r in legacy_rules()]
    out: List[Issue] = []
    used: Dict[Tuple[str, str], int] = {}
    for rel, base, names, module in _rule_targets(ws):
        if not scope.includes(rel):
            continue
        text = read_page(ws, rel)
        if text is None:
            continue
        for start, end, ln, indent, _num, _ch in rule_lines(text, include_block=False):
            norms = normalize_rule(ln, base, names)
            for fp, replace in table:
                if not any(fp in n for n in norms):
                    continue
                marker = grammar._MARKER.match(ln.lstrip("﻿"))
                prefix = marker.group(0) if marker else "- "
                nl = text[start:end][len(ln):]
                new = prefix + render_replacement(replace, base) + nl
                from .sessionlog import identifiers
                lost = sorted(identifiers(ln) - identifiers(new))
                if lost:  # the line holds more than the superseded rule: replacing it would drop the rest
                    out.append(Issue(22, rel, _subject(used, rel, "legacy %s" % fp[:60]), "blocking", module,
                                     "`%s` holds a superseded rule inside a longer line: `%s`" % (rel, ln.strip()[:160]),
                                     "replace only the superseded sentence with `%s` and keep the rest of the line "
                                     "(it also names %s)" % (render_replacement(replace, base),
                                                             ", ".join("`%s`" % t for t in lost))))
                    break
                out.append(Issue(22, rel, _subject(used, rel, "legacy %s" % fp[:60]), "blocking", module,
                                 "`%s` holds a superseded rule: `%s`" % (rel, ln.strip()[:160]),
                                 "replace it with `%s`" % new.strip(),
                                 {"kind": "replace_line", "safe": True, "file": rel, "start": start, "end": end,
                                  "old": text[start:end], "new": new}))
                break
    return out


# --- check 23: module rule in root AGENTS.md ------------------------------------

def _names_module(line: str, name: str) -> bool:
    """A name with a capital letter is an identifier: any whole-word use counts. An all-lowercase name
    (backend, api) is also an ordinary word: only `name`, "name module" or "module name" count."""
    if len(name) < 3:
        return False
    word = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
    if name != name.lower():
        return bool(re.search(word, _TICK.sub(" ", line)))
    if any(t.strip().lower() == name for t in _TICK.findall(line)):
        return True
    return bool(re.search(word + r"\s+module(?!\w)|(?<!\w)module\s+" + word, line, re.IGNORECASE))


def check_module_in_root(ws, scope: Scope) -> List[Issue]:
    if not scope.includes("AGENTS.md"):
        return []
    text = read_page(ws, "AGENTS.md")
    if text is None:
        return []
    out: List[Issue] = []
    used: Dict[Tuple[str, str], int] = {}
    for _s, _e, ln, _i, _n, _c in rule_lines(text, include_block=False):
        hit = None
        paths = []
        for m in _TICK.finditer(ln):
            if alwaysread._is_path(m.group(1)):
                paths.append(alwaysread._resolve("", m.group(1)))
        for m in _LINK.finditer(ln):
            if "://" not in m.group(2):
                paths.append(alwaysread._resolve("", m.group(2).split("#", 1)[0]))
        for mod in ws.modules:
            dirs = [d for d in (alwaysread._norm(mod.path), alwaysread._norm(mod.wiki)) if alwaysread._usable(d)]
            if any(p == d or p.startswith(d + "/") for p in paths for d in dirs):
                hit = mod
                break
            if any(_names_module(ln, n) for n in [mod.name] + list(mod.aliases)):
                hit = mod
                break
        if hit is None:
            continue
        target = (alwaysread._norm(hit.path) + "/AGENTS.md") if alwaysread._usable(alwaysread._norm(hit.path)) \
            else "the module AGENTS.md"
        out.append(Issue(23, "AGENTS.md", _subject(used, "AGENTS.md", "module rule %s" % grammar._fold(ln)[:60]),
                         "minor", hit.name, "root `AGENTS.md` names module %s: `%s`" % (hit.name, ln.strip()[:160]),
                         "move it to `%s`" % target))
    return out


register_check(22, check_legacy)
register_check(23, check_module_in_root)
