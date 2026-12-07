"""Checks 18 (always-read budget) and 19 (always-read grammar); remove_line / replace_line fixers."""
from __future__ import annotations

import posixpath
import re
from typing import Dict, List, Optional, Tuple

from . import alwaysread, grammar
from .checks import read_page, register_check, register_fixer
from .issues import Issue, Scope
from .workspace import KbError

OVERFLOW_HOME: Dict[str, str] = {
    "agents-root": "move long procedures to `knowledge-base/shared/rules/<topic>.md` and keep a conditional read line; "
                   "move module rules to the module `AGENTS.md`",
    "agents-module": "move module detail to module wiki topic pages and keep a conditional read line; "
                     "delete lines that repeat root `AGENTS.md`",
    "known-issues": "move full entries to `knowledge-base/shared/known-issues/` (module problems: the module "
                    "`known-issues/` folder) and keep one line `- [slug](full entry): required handling`",
    "index": "move rules and prose to module topic pages; keep one page line per page",
    "modules": "keep only registry fields in `modules.md`; move notes to the module `AGENTS.md` or wiki",
    "rule-file": "move rules to `AGENTS.md` and keep only the pointer line",
    "session-root": "for work in one module keep only the heading and `Last active module`; "
                    "details go to the module `session_state.md`",
    "session-module": "shorten the latest entry; durable detail goes to wiki pages",
    "other": "move detail to a page read on demand and make its read line conditional",
}

REASON_TEXT = {
    "long-line": "list line longer than %(max_line)d characters",
    "no-link": "line is not an allowed entry (needs a link to its full page or a group link)",
    "paragraph": "prose, nested or heading line not allowed in this file",
    "history": "history line (dated or release note) in an always-read file",
    "symptom-block": "full incident block (symptom/cause) in an always-read file",
    "duplicate": "exact duplicate of an earlier line in the same file",
    "not-pointer": "rule file holds more than the pointer to `AGENTS.md`",
    "pointer-first": "first rule is not the pointer `- Read ../AGENTS.md first.`",
    "session-heading": "latest entry heading is not `## YYYY-MM-DD - <summary>`",
    "broken-link": "link does not resolve",
}

_LINK = re.compile(r"\]\(([^)\s]+)\)")


def _cfg(ws) -> dict:
    return ws.config.get("always_read") or {}


def _usable(p: str) -> bool:
    return bool(p) and "<" not in p and ">" not in p


def _norm(p: str) -> str:
    return alwaysread._norm(p)


def grammar_files(ws) -> List[Tuple[str, str, str]]:
    """(rel, kind, module) for every existing file that has a grammar, on demand or always read."""
    out: List[Tuple[str, str, str]] = []
    seen = set()

    def add(rel: str, module: str) -> None:
        if rel in seen or not (ws.root / rel).is_file():
            return
        kind = alwaysread.kind_of(ws, rel)
        if kind:
            seen.add(rel)
            out.append((rel, kind, module))

    for rel in ("AGENTS.md", "known_issues.md", "modules.md", "session_state.md"):
        add(rel, "")
    for name in _cfg(ws).get("rule_files") or []:
        add(name, "")
    for m in ws.modules:
        path, wiki = _norm(m.path), _norm(m.wiki)
        if _usable(path):
            for name in ["AGENTS.md", "session_state.md"] + list(_cfg(ws).get("rule_files") or []):
                add(path + "/" + name, m.name)
        if _usable(wiki):
            for name in ("INDEX.md", "known-issues.md"):
                add(wiki + "/" + name, m.name)
    return out


def _text(ws, rel: str) -> Optional[str]:
    return read_page(ws, rel)


def file_tokens(ws, entry) -> int:
    text = _text(ws, entry.rel)
    if text is None:
        return 0
    return alwaysread.estimate_tokens(alwaysread.measured_text(text, entry.part))


def _module_agents(ws, name: str) -> str:
    for m in ws.modules:
        if m.name == name and _usable(_norm(m.path)):
            rel = _norm(m.path) + "/AGENTS.md"
            if (ws.root / rel).is_file():
                return rel
    return "AGENTS.md"


def check_budget(ws, scope: Scope) -> List[Issue]:
    cfg = _cfg(ws)
    out: List[Issue] = []
    per_module = alwaysread.manifest(ws)
    entries = {}
    for e in alwaysread.root_manifest(ws):
        entries[(e.rel, e.part)] = e
    for lst in per_module.values():
        for e in lst:
            entries.setdefault((e.rel, e.part), e)
    sizes = {k: file_tokens(ws, e) for k, e in entries.items()}
    for (rel, part), e in sorted(entries.items()):
        if e.budget <= 0 or not scope.includes(rel):
            continue
        n = sizes[(rel, part)]
        if n > e.budget:
            what = "latest entry of %s" % rel if part == "latest" else rel
            out.append(Issue(18, rel, "budget", "blocking", e.module or "",
                             "%s is over its always-read budget (%d / %d estimated tokens)" % (what, n, e.budget),
                             "%s; run `kb budget plan` to move the overflow without losing it" % OVERFLOW_HOME[e.kind]))
    total_budget = int(cfg.get("start_total") or 0)
    if total_budget > 0:
        for name, lst in per_module.items():
            total = sum(sizes.get((e.rel, e.part), 0) for e in lst)
            if total <= total_budget:
                continue
            rel = _module_agents(ws, name)
            largest = max(lst, key=lambda e: sizes.get((e.rel, e.part), 0))
            out.append(Issue(18, rel, "start path %s" % name, "blocking", name,
                             "start path of module %s is over budget (%d / %d estimated tokens; largest file %s)"
                             % (name, total, total_budget, largest.rel),
                             "shrink the largest always-read files of this path; run `kb budget` for sizes and "
                             "`kb budget plan` for the repair"))
    return out


def _broken_links(ws, rel: str, text: str) -> List[grammar.Violation]:
    out = []
    base = posixpath.dirname(rel)
    for n, start, end, ln in grammar._lines(text):
        for m in _LINK.finditer(ln):
            target = m.group(1).split("#", 1)[0]
            if not target or "://" in target or target.startswith("mailto:") or not _usable(target):
                continue
            path = posixpath.normpath(posixpath.join(base, target)) if base else posixpath.normpath(target)
            if not (ws.root / path).exists():
                out.append(grammar.Violation(n, start, end, ln, "broken-link"))
                break
    return out


def check_grammar(ws, scope: Scope) -> List[Issue]:
    cfg = _cfg(ws)
    max_line = int(cfg.get("max_line") or 0) or 10 ** 9
    patterns = list(cfg.get("history_patterns") or [])
    out: List[Issue] = []
    for rel, kind, module in grammar_files(ws):
        if not scope.includes(rel):
            continue
        text = _text(ws, rel)
        if text is None:
            continue
        viol = grammar.check_text(kind, text, max_line, patterns)
        if rel == "known_issues.md":
            viol += _broken_links(ws, rel, text)
        used: Dict[str, int] = {}
        for v in sorted(viol, key=lambda x: x.start):
            subject = ("%s %s" % (v.reason, grammar._fold(v.text)[:60])).strip()
            used[subject] = used.get(subject, 0) + 1
            if used[subject] > 1:
                subject = "%s (%d)" % (subject, used[subject])
            fix = None
            if v.reason == "duplicate":
                fix = {"kind": "remove_line", "safe": True, "file": rel, "start": v.start, "end": v.end, "old": text[v.start:v.end]}
            reason = REASON_TEXT[v.reason] % {"max_line": max_line}
            out.append(Issue(19, rel, subject, "blocking", module,
                             "%s line %d: %s: `%s`" % (rel, v.line, reason, v.text.strip()[:120]),
                             "remove the later copy" if fix else OVERFLOW_HOME.get(kind, OVERFLOW_HOME["other"])
                             + "; `kb budget plan` proposes the move",
                             fix))
    return out


def _span(ws, fix: dict, journal) -> Tuple[str, int, int]:
    text = journal.read_text(fix["file"])
    start, end = int(fix["start"]), int(fix["end"])
    if text[start:end] != fix["old"]:
        raise KbError("%s changed since the check (expected `%s` at %d)" % (fix["file"], fix["old"].strip(), start))
    return text, start, end


def fix_remove_line(ws, fix: dict, journal) -> None:
    text, start, end = _span(ws, fix, journal)
    journal.write_text(fix["file"], text[:start] + text[end:], "remove_line")


def fix_replace_line(ws, fix: dict, journal) -> None:
    text, start, end = _span(ws, fix, journal)
    journal.write_text(fix["file"], text[:start] + fix["new"] + text[end:], "replace_line")


register_check(18, check_budget)
register_check(19, check_grammar)
register_fixer("remove_line", fix_remove_line)
register_fixer("replace_line", fix_replace_line)
