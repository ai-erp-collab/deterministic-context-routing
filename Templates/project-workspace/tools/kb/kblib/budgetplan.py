"""kb budget: report, plan and apply the repair of always-read files without losing content (spec section 6)."""
from __future__ import annotations

import hashlib
import json
import posixpath
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import alwaysread, budget, grammar, rules, sessionlog
from .checks import Scope, read_page, run_checks
from .workspace import KbError

PLAN_FILE = "budget-plan.json"
DEFAULT_PURPOSE_HEADINGS = ["purpose", "overview", "about", "scope", "summary", "description", "start with"]
DEFAULT_RESOLVED = [r"\*\*\s*status\s*:?\s*\*\*:?\s*(resolved|fixed|closed)\b", r"\((resolved|fixed)\)"]
_REQUIRED = re.compile(r"\*\*\s*required handling\s*:?\s*\*\*\s*:?\s*(.+)$", re.IGNORECASE)
_H2 = re.compile(r"^##[ \t]+(.+?)\s*$")


@dataclass
class ApplyResult:
    run_id: str = ""
    moved: int = 0
    removed: int = 0
    missing: List[str] = field(default_factory=list)
    undone: bool = False
    refused: str = ""


# --- helpers -------------------------------------------------------------------

def _cfg(ws) -> dict:
    return ws.config.get("always_read") or {}


def slugify(title: str) -> str:
    s = re.sub(r"[^\w\s-]", "", title.strip().lower())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s or "general"


def _sha(ws, rel: str) -> Optional[str]:
    p = ws.root / rel
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def _line_no(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _lines_field(text: str, start: int, end: int) -> str:
    a, b = _line_no(text, start), _line_no(text, max(start, end - 1))
    return str(a) if a == b else "%d-%d" % (a, b)


def _wiki_of(ws, module: str) -> Optional[str]:
    for m in ws.modules:
        if m.name == module and alwaysread._usable(alwaysread._norm(m.wiki)):
            return alwaysread._norm(m.wiki)
    return None


def _modules_named(ws, text: str) -> List[str]:
    found = []
    plain = rules._TICK.sub(" ", text)
    ticks = [alwaysread._resolve("", t) for t in rules._TICK.findall(text) if alwaysread._is_path(t)]
    for m in ws.modules:
        dirs = [d for d in (alwaysread._norm(m.path), alwaysread._norm(m.wiki)) if alwaysread._usable(d)]
        named = any(len(n) >= 3 and re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", plain) for n in [m.name] + m.aliases)
        if named or any(p == d or p.startswith(d + "/") for p in ticks for d in dirs):
            found.append(m.name)
    return found


def _overflow_page(ws, rel: str, kind: str, module: str) -> Optional[str]:
    wiki = _wiki_of(ws, module) if module else None
    if kind == "known-issues":
        if rel == "known_issues.md":
            return "knowledge-base/shared/known-issues/general.md"
        return posixpath.dirname(rel) + "/known-issues/general.md"
    if kind == "agents-root":
        return "knowledge-base/shared/rules/general.md"
    if kind == "agents-module" and wiki:
        return wiki + "/rules.md"
    if kind == "index":
        return posixpath.dirname(rel) + "/concept.md"
    return None


def _item(text: str, rel: str, start: int, end: int, kind: str, action: str, target: str = "",
          heading: Optional[str] = None, keep_line: str = "", decide: bool = False, why: str = "") -> dict:
    return {"file": rel, "lines": _lines_field(text, start, end), "kind": kind, "action": action, "target": target,
            "heading": heading, "keep_line": keep_line, "decide": decide, "why": why,
            "start": start, "end": end, "text": text[start:end]}


def _sections(text: str) -> List[Tuple[int, int, Optional[str]]]:
    """(start, end, H2 title) of each H2 section; text before the first H2 has title None."""
    out, cur_start, cur_title = [], 0, None
    for _n, start, _end, ln in grammar._lines(text):
        m = _H2.match(ln.lstrip("﻿"))
        if m:
            out.append((cur_start, start, cur_title))
            cur_start, cur_title = start, m.group(1)
    out.append((cur_start, len(text), cur_title))
    return [s for s in out if s[1] > s[0]]


def _generic(ws, rel: str, kind: str, module: str, text: str, v) -> dict:
    if v.reason == "duplicate":
        return _item(text, rel, v.start, v.end, "duplicate", "remove", why="exact duplicate of an earlier line")
    page = _overflow_page(ws, rel, kind, module)
    if v.reason == "history" and page:
        return _item(text, rel, v.start, v.end, "history", "move", page, "History",
                     why="history line: kept in the History section of the overflow page")
    return _item(text, rel, v.start, v.end, v.reason, "keep", page or "", None, "", True,
                 "no fixed rule (%s): set action move with target and keep_line, remove, or keep" % v.reason)


# --- proposals per file kind ---------------------------------------------------------

def _known_issue_items(ws, rel: str, module: str, text: str, viol, max_line: int) -> List[dict]:
    out = []
    markers = _cfg(ws).get("resolved_markers") or DEFAULT_RESOLVED
    covered: List[Tuple[int, int]] = []
    for start, end, title in _sections(text):
        if title is None or title.strip() == "Workspace Health":
            continue
        if not any(v.reason == "symptom-block" and start <= v.start < end for v in viol):
            continue
        block = text[start:end]
        covered.append((start, end))
        slug = slugify(title)
        if rel == "known_issues.md":
            named = _modules_named(ws, block)
            wiki = _wiki_of(ws, named[0]) if len(named) == 1 else None
            target = (wiki + "/known-issues/general.md") if wiki else "knowledge-base/shared/known-issues/general.md"
            why = ("entry names exactly one module (%s)" % named[0]) if wiki else (
                "entry names several modules (%s)" % ", ".join(named) if named else "entry names no module")
        else:
            target = posixpath.dirname(rel) + "/known-issues/general.md"
            why = "module known-issues entry"
        if any(re.search(p, block, re.IGNORECASE | re.MULTILINE) for p in markers):
            out.append(_item(text, rel, start, end, "resolved-entry", "move", target, "Resolved", "", True,
                             why + "; resolved: moves to the Resolved section without a keep line"))
            continue
        keep = ""
        for ln in block.splitlines():
            m = _REQUIRED.search(ln)
            if m:
                first = re.split(r"(?<=[.!?])\s+", m.group(1).strip(), maxsplit=1)[0]
                link = posixpath.relpath(target, posixpath.dirname(rel) or ".")
                keep = "- [%s](%s#%s): %s" % (slug, link, slug, first)
                break
        if len(keep) > max_line:
            keep = ""
        out.append(_item(text, rel, start, end, "legacy-entry", "move", target, None, keep, True,
                         why + ("" if keep else "; no short Required handling: write keep_line")))
    for v in viol:
        if any(s <= v.start < e for s, e in covered):
            continue
        out.append(_generic(ws, rel, "known-issues", module, text, v))
    return out


def _index_items(ws, rel: str, module: str, text: str, viol) -> List[dict]:
    out, purpose = [], [p.lower() for p in (_cfg(ws).get("purpose_headings") or DEFAULT_PURPOSE_HEADINGS)]
    wiki = posixpath.dirname(rel)
    rows = [v for v in viol if v.reason in ("paragraph", "no-link", "long-line")]
    rest = [v for v in viol if v not in rows]
    sections = _sections(text)

    def section_of(off: int) -> Optional[str]:
        for s, e, t in sections:
            if s <= off < e:
                return t
        return None

    groups: List[List] = []
    for v in rows:
        if groups and section_of(groups[-1][-1].start) == section_of(v.start) \
                and not text[groups[-1][-1].end:v.start].strip():
            groups[-1].append(v)
        else:
            groups.append([v])
    for g in groups:
        start, end, title = g[0].start, g[-1].end, section_of(g[0].start)
        prose = all(v.reason == "paragraph" for v in g) or (title or "").strip().lower() in purpose
        if prose:
            out.append(_item(text, rel, start, end, "index-prose", "move", wiki + "/concept.md", title or "Purpose",
                             "", True, "index prose: an index holds page lines only"))
        else:
            target = "%s/%s.md" % (wiki, slugify(title or "rules"))
            out.append(_item(text, rel, start, end, "index-rule", "move", target, "Rules", "", True,
                             "rule in an index: it belongs on a topic page"))
    for v in rest:
        out.append(_generic(ws, rel, "index", module, text, v))
    return out


def _agents_section_item(ws, text: str) -> Optional[dict]:
    best = None
    for start, end, title in _sections(text):
        if title is None or title.strip() == "Workspace Health":
            continue
        chunk = text[start:end]
        if alwaysread.BLOCK_BEGIN in chunk:
            continue
        size = alwaysread.estimate_tokens(chunk)
        if best is None or size > best[0]:
            best = (size, start, end, title)
    if best is None:
        return None
    _size, start, end, title = best
    target = "knowledge-base/shared/rules/%s.md" % slugify(title)
    keep = "- Read `%s` before <when this applies>." % target
    return _item(text, "AGENTS.md", start, end, "agents-section", "move", target, None, keep, True,
                 "root AGENTS.md over budget: its largest section moves to a rules page; "
                 "write the condition into keep_line")


def _root_session_items(ws, module_filter: Optional[str]) -> List[dict]:
    text = read_page(ws, "session_state.md")
    if not text:
        return []
    es = sessionlog.entries(text)
    if not es:
        return []
    latest = es[0]
    module = sessionlog.one_module(latest.title, ws)
    if module is None or (module_filter and module != module_filter):
        return []
    extra = sessionlog.extra_lines(latest)
    if not extra:
        return []
    log = sessionlog.module_log(ws, module)
    mod_text = read_page(ws, log) if log else None
    same_day = None
    for e in sessionlog.entries(mod_text or ""):
        if e.date == latest.date:
            same_day = mod_text[e.start:e.end]
            break
    title = latest.title
    for alias, name in sessionlog._names(ws):
        if name == module and title.lower().startswith(alias.lower()):
            title = title[len(alias):].lstrip(": ").strip() or latest.title
            break
    out = []
    for start, end, ln in extra:
        if same_day is not None:
            ids = sessionlog.identifiers(ln)
            missing = sorted(i for i in ids if i not in same_day)
            if not ids:
                out.append(_item(text, "session_state.md", start, end, "root-session", "remove", log, None, "", True,
                                 "no identifiers to check against the %s entry of %s" % (latest.date, log)))
            elif missing:
                out.append(_item(text, "session_state.md", start, end, "root-session", "remove", log, None, "", True,
                                 "missing in the %s entry of %s: %s" % (latest.date, log, ", ".join(missing))))
            else:
                out.append(_item(text, "session_state.md", start, end, "root-session", "remove", log, None, "", False,
                                 "every identifier is in the %s entry of %s" % (latest.date, log)))
        elif log:
            out.append(_item(text, "session_state.md", start, end, "root-session", "move", log,
                             "%s - %s" % (latest.date, title), "", False,
                             "%s has no %s entry: the lines become one" % (log, latest.date)))
    return out


# --- plan ---------------------------------------------------------------------------

def make_plan(ws, module: Optional[str]) -> dict:
    cfg = _cfg(ws)
    max_line = int(cfg.get("max_line") or 0) or 10 ** 9
    patterns = list(cfg.get("history_patterns") or [])
    items: List[dict] = []
    files = [(r, k, m) for r, k, m in budget.grammar_files(ws) if module is None or m == module]
    for rel, kind, mod in files:
        text = read_page(ws, rel)
        if text is None:
            continue
        viol = grammar.check_text(kind, text, max_line, patterns)
        if kind == "known-issues":
            items += _known_issue_items(ws, rel, mod, text, viol, max_line)
        elif kind == "index":
            items += _index_items(ws, rel, mod, text, viol)
        else:
            items += [_generic(ws, rel, kind, mod, text, v) for v in viol]
    wanted = {r for r, _k, _m in files} | {r for r in rules.skill_files(ws) if module is None}
    issues = run_checks(ws, Scope(None), {18, 20})
    for i in issues:
        if i.check != 20 or i.file not in wanted or i.severity != "blocking":
            continue
        text = read_page(ws, i.file) or ""
        if i.fix and i.fix.get("kind") == "remove_line":
            items.append(_item(text, i.file, i.fix["start"], i.fix["end"], "duplicate", "remove",
                               why="repeats root AGENTS.md, which is read first"))
    if module is None and any(i.check == 18 and i.file == "AGENTS.md" and i.subject == "budget" for i in issues):
        it = _agents_section_item(ws, read_page(ws, "AGENTS.md") or "")
        if it:
            items.append(it)
    items += _root_session_items(ws, module)
    items = _drop_overlaps(items)
    items.sort(key=lambda it: (it["file"], it["start"]))
    for n, it in enumerate(items, 1):
        it["id"] = n
    hashed = sorted({it["file"] for it in items} | {it["target"] for it in items if it["target"]})
    return {"version": 1, "files": {rel: _sha(ws, rel) for rel in hashed}, "items": items}


_BLOCK_KINDS = ("legacy-entry", "resolved-entry", "agents-section", "index-rule", "index-prose")


def _drop_overlaps(items: List[dict]) -> List[dict]:
    blocks = [it for it in items if it["kind"] in _BLOCK_KINDS]
    out, seen = list(blocks), set()
    for it in items:
        if it["kind"] in _BLOCK_KINDS:
            continue
        key = (it["file"], it["start"], it["end"])
        if key in seen:
            continue
        if any(b["file"] == it["file"] and b["start"] < it["end"] and it["start"] < b["end"] for b in blocks):
            continue
        seen.add(key)
        out.append(it)
    return out


def write_plan(ws, plan: dict) -> str:
    ws.make_data_dir()
    path = ws.data_dir / PLAN_FILE
    path.write_bytes((json.dumps(plan, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return ws.rel(path)


def load_plan(ws) -> Optional[dict]:
    path = ws.data_dir / PLAN_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise KbError("%s is not valid JSON: %s" % (path, exc))
    return data if isinstance(data, dict) else None


# --- report -------------------------------------------------------------------------

def report(ws) -> List[str]:
    per_module = alwaysread.manifest(ws)
    entries: Dict[Tuple[str, str], object] = {}
    for e in alwaysread.root_manifest(ws):
        entries[(e.rel, e.part)] = e
    for lst in per_module.values():
        for e in lst:
            entries.setdefault((e.rel, e.part), e)
    sizes = {k: budget.file_tokens(ws, e) for k, e in entries.items()}
    out = []
    for (rel, part), e in entries.items():
        name = rel + ("#latest" if part == "latest" else "")
        mark = " OVER" if e.budget > 0 and sizes[(rel, part)] > e.budget else ""
        out.append("%s  %d / %s%s" % (name, sizes[(rel, part)], e.budget if e.budget > 0 else "-", mark))
    total = int(_cfg(ws).get("start_total") or 0)
    for name, lst in per_module.items():
        n = sum(sizes.get((e.rel, e.part), 0) for e in lst)
        mark = " OVER" if total > 0 and n > total else ""
        out.append("start path %s: %d / %s%s" % (name, n, total if total > 0 else "-", mark))
    return out


# --- apply --------------------------------------------------------------------------

def _title_for(ws, target: str) -> str:
    base = posixpath.splitext(posixpath.basename(target))[0]
    words = base.replace("-", " ").replace("_", " ").strip().title() or "Notes"
    if posixpath.basename(posixpath.dirname(target)) == "known-issues":
        owner = "Shared" if target.startswith("knowledge-base/shared/") else (ws.module_for(target) or "Module")
        return "%s %s Known Issues" % (owner, words)
    return words


def _insert_under(page: str, heading: Optional[str], block: str) -> str:
    if not page.endswith("\n"):
        page += "\n"
    if heading is None:
        return page + ("" if page.endswith("\n\n") else "\n") + block
    lines = page.splitlines(True)
    pos = None
    for idx, ln in enumerate(lines):
        if ln.rstrip("\r\n").strip() == "## " + heading:
            pos = idx + 1
            while pos < len(lines) and not lines[pos].startswith("#"):
                pos += 1
            break
    if pos is None:
        return page + ("" if page.endswith("\n\n") else "\n") + "## %s\n\n" % heading + block
    head = "".join(lines[:pos]).rstrip("\r\n") + "\n"
    tail = "".join(lines[pos:])
    if head.rstrip("\n").endswith("## " + heading):
        head += "\n"  # empty section: blank line after its heading
    return head + block + ("\n" + tail if tail else "")


def _index_for(ws, target: str) -> Optional[str]:
    d = posixpath.dirname(target)
    while d and d.startswith("knowledge-base"):
        cand = d + "/INDEX.md"
        if (ws.root / cand).is_file():
            return cand
        d = posixpath.dirname(d)
    return None


def _ensure_block(t: str) -> str:
    return t if t.endswith("\n") else t + "\n"


def apply_plan(ws, plan: dict, journal) -> ApplyResult:
    items = list(plan.get("items") or [])
    still = [str(it.get("id")) for it in items if it.get("decide")]
    if still:
        return ApplyResult(refused="decide: items %s still need a decision (edit action, target, keep_line; "
                                   "then set decide to false)" % ", ".join(still))
    for rel, sha in (plan.get("files") or {}).items():
        if _sha(ws, rel) != sha:
            return ApplyResult(refused="%s changed since the plan was made: run `kb budget plan` again" % rel)
    active = [it for it in items if it.get("action") in ("move", "remove")]
    for it in active:
        if it["action"] == "move" and not it.get("target"):
            return ApplyResult(refused="item %s: move without target" % it.get("id"))
        text = read_page(ws, it["file"]) or ""
        if text[int(it["start"]):int(it["end"])] != it["text"]:
            return ApplyResult(refused="%s changed since the plan was made: run `kb budget plan` again" % it["file"])
    if not active:
        return ApplyResult()
    sources = sorted({it["file"] for it in active})
    for it in active:  # offsets into a source would be applied to text the target step already changed
        if it["action"] == "move" and it["target"] in sources:
            return ApplyResult(refused="item %s: target %s is also a source of this plan; choose another target"
                                       % (it.get("id"), it["target"]))
    before = {rel: read_page(ws, rel) for rel in sources}
    run_id = journal.start_run("budget apply")
    moved = removed = 0
    # 1. targets: append, never overwrite
    targets: Dict[str, List[dict]] = {}
    for it in sorted(active, key=lambda x: x["id"]):
        if it["action"] == "move":
            targets.setdefault(it["target"], []).append(it)
    for target, group in targets.items():
        exists = journal.exists(target)
        if posixpath.basename(target) == "session_state.md":
            entries: Dict[str, List[str]] = {}
            for it in group:
                entries.setdefault(it.get("heading") or "", []).append(_ensure_block(it["text"]))
            head = "".join("## %s\n%s%s\n" % (h, "".join(lines), alwaysread.STOP_MARKER) for h, lines in entries.items())
            page = head + (journal.read_text(target) if exists else "")
        else:
            page = journal.read_text(target) if exists else "# %s\n\nconfidence: inferred\n" % _title_for(ws, target)
            for it in group:
                page = _insert_under(page, it.get("heading"), _ensure_block(it["text"]))
        journal.write_text(target, page, "budget apply")
        moved += len(group)
        index = _index_for(ws, target) if not exists else None
        if index:
            itext = journal.read_text(index)
            link = posixpath.relpath(target, posixpath.dirname(index))
            if link not in itext:
                if itext and not itext.endswith("\n"):
                    itext += "\n"
                journal.write_text(index, itext + "- `%s`: %s\n" % (link, _title_for(ws, target)), "budget apply")
    # 2. sources: from the end backwards, keep line where the block was
    homes: Dict[str, Tuple[str, List[str]]] = {}
    for rel in sources:
        text = journal.read_text(rel)
        nl = "\r\n" if "\r\n" in text else "\n"
        for it in sorted((x for x in active if x["file"] == rel), key=lambda x: -int(x["start"])):
            s, e = int(it["start"]), int(it["end"])
            keep = it.get("keep_line") or ""
            home = _keep_home(ws, it)
            if keep and home:
                homes.setdefault(home[0], (home[1], []))[1].append(_relink(keep, rel, home[0]))
                keep = ""
            text = text[:s] + (keep + nl if keep else "") + text[e:]
            if it["action"] == "remove":
                removed += 1
        journal.write_text(rel, text, "budget apply")
    # 3. a module problem's one-line rule belongs in that module's known-issues.md, read only by that module
    for home, (module, lines) in sorted(homes.items()):
        page = journal.read_text(home) if journal.exists(home) else _MODULE_KI % module
        nl = "\r\n" if "\r\n" in page else "\n"
        if page and not page.endswith("\n"):
            page += nl
        page += "".join(ln + nl for ln in reversed(lines))  # sources were walked from the end
        journal.write_text(home, page, "budget apply")
    missing = verify(ws, plan, before)
    if missing:
        journal.undo(run_id)
        return ApplyResult(run_id=run_id, moved=moved, removed=removed, missing=missing, undone=True)
    return ApplyResult(run_id=run_id, moved=moved, removed=removed)


_MODULE_KI = "# %s Known Issues\n\nOne line per recurring module problem: `- [slug](full entry): required handling`.\n"
_KEEP_LINK = re.compile(r"^(-[ \t]+\[[^\]]+\]\()([^)#\s]+)((?:#[^)\s]*)?\).*)$")


def _keep_home(ws, item: dict) -> Optional[Tuple[str, str]]:
    """(module known-issues.md, module) when a root known_issues.md entry moves into a module's known-issues/."""
    if item.get("file") != "known_issues.md" or item.get("action") != "move":
        return None
    target = item.get("target") or ""
    for m in ws.modules:
        wiki = alwaysread._norm(m.wiki)
        if alwaysread._usable(wiki) and target.startswith(wiki + "/known-issues/"):
            return wiki + "/known-issues.md", m.name
    return None


def _relink(keep: str, source: str, home: str) -> str:
    m = _KEEP_LINK.match(keep)
    if not m or "://" in m.group(2):
        return keep
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), m.group(2)))
    return m.group(1) + posixpath.relpath(path, posixpath.dirname(home) or ".") + m.group(3)


def _norm_nl(t: str) -> str:
    return t.replace("\r\n", "\n")


def _corpus(ws, extra: List[str]) -> List[str]:
    rels = set(extra) | {r for r, _k, _m in budget.grammar_files(ws)}
    for m in ws.modules:
        log = sessionlog.module_log(ws, m.name)
        if log:
            rels.add(log)
    rels |= set(rules.skill_files(ws))
    return sorted(rels)


def verify(ws, plan: dict, before: Dict[str, str]) -> List[str]:
    """Missing identifiers or blocks after apply; empty when nothing was lost."""
    active = [it for it in plan.get("items") or [] if it.get("action") in ("move", "remove")]
    missing: List[str] = []
    for it in active:
        if it["action"] != "move":
            continue
        page = _norm_nl(read_page(ws, it["target"]) or "")
        if _norm_nl(it["text"]).strip("\n") not in page:
            missing.append("block of item %s not in %s" % (it.get("id"), it["target"]))
    wanted = set()
    for it in active:
        wanted |= sessionlog.identifiers(it["text"])
    if not wanted:
        return missing
    files = _corpus(ws, list(before) + [it["target"] for it in active if it.get("target")])
    texts = [read_page(ws, r) or "" for r in files]
    left = {w for w in wanted if not any(w in t for t in texts)}
    if left:
        kb = ws.root / "knowledge-base"
        if kb.is_dir():
            for p in kb.rglob("*.md"):
                if not left:
                    break
                t = read_page(ws, p.relative_to(ws.root).as_posix()) or ""
                left = {w for w in left if w not in t}
    return missing + sorted(left)
