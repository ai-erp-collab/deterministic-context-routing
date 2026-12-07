"""Migration 003: always-read budget (config defaults, overflow homes, module read line).

It moves no content and removes no lines: it adds the `always_read` config defaults the project
does not set, the shared known-issues index, an empty `known-issues.md` per registered module with
its index line and an unconditional read line in the module `AGENTS.md`. The session templates and
the kb block of root `AGENTS.md` arrive through the files and managed-blocks steps. The repair of
existing content is `kb budget plan` / `apply`."""
from __future__ import annotations

import copy
import posixpath
from typing import List

from . import Question
from .. import alwaysread
from ..workspace import DEFAULT_CONFIG

ID = "003"
SHARED_INDEX = "knowledge-base/shared/known-issues/INDEX.md"
SHARED_INDEX_TEXT = ("# Shared Known Issues\n\n"
                     "Full entries behind the one-line rules of the root known_issues.md, one page per group.\n")
MODULE_KI = "# %s Known Issues\n\nOne line per recurring module problem: `- [slug](full entry): required handling`.\n"


def needs(ws) -> bool:
    return ID not in ws.config.get("migrations_applied", [])


def questions(ws) -> List[Question]:
    return []


def _fill(target: dict, defaults: dict) -> None:
    for k, v in defaults.items():
        if k not in target:
            target[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(target[k], dict):
            _fill(target[k], v)


def _add_line(journal, rel: str, line: str, after_prefix: str = "") -> bool:
    """Append line to rel (or insert it after the first line starting with after_prefix); never twice."""
    text = journal.read_text(rel)
    if line in text.splitlines():
        return False
    lines = text.splitlines(True)
    nl = "\r\n" if "\r\n" in text else "\n"
    pos = None
    if after_prefix:
        for idx, ln in enumerate(lines):
            if ln.lstrip("﻿").startswith(after_prefix):
                pos = idx + 1
                break
    if pos is None:
        if text and not text.endswith(("\n",)):
            text += nl
        new = text + line + nl
    else:
        new = "".join(lines[:pos]) + line + nl + "".join(lines[pos:])
    journal.write_text(rel, new, "m003_add_line")
    return True


def apply(ws, answers: dict, journal) -> List[str]:
    out = []
    ar = ws.config.setdefault("always_read", {})
    _fill(ar, DEFAULT_CONFIG["always_read"])
    out.append("always_read defaults added to .kb/config.json where the project sets none")
    if not journal.exists(SHARED_INDEX):
        journal.write_text(SHARED_INDEX, SHARED_INDEX_TEXT, "m003_shared_index")
        out.append("created %s" % SHARED_INDEX)
    if journal.exists("knowledge-base/shared/INDEX.md"):
        if "known-issues/" not in journal.read_text("knowledge-base/shared/INDEX.md"):
            _add_line(journal, "knowledge-base/shared/INDEX.md",
                      "- `known-issues/INDEX.md`: full entries behind the one-line rules of the root known_issues.md.")
    for m in ws.modules:
        path, wiki = alwaysread._norm(m.path), alwaysread._norm(m.wiki)
        if not alwaysread._usable(wiki):
            continue
        ki = wiki + "/known-issues.md"
        if not journal.exists(ki):
            journal.write_text(ki, MODULE_KI % m.name, "m003_module_known_issues")
            out.append("created %s" % ki)
        index = wiki + "/INDEX.md"
        if journal.exists(index) and "known-issues.md" not in journal.read_text(index):
            _add_line(journal, index, "- `known-issues.md`: recurring %s problems and their required handling" % m.name)
        agents = path + "/AGENTS.md" if alwaysread._usable(path) else ""
        if agents and journal.exists(agents):
            rel = posixpath.relpath(ki, path)
            text = journal.read_text(agents)
            if rel not in text and ki not in text:
                line = "- Read `%s` before non-trivial work." % rel
                _add_line(journal, agents, line, after_prefix="- Read `../")
                out.append("%s reads %s" % (agents, rel))
    return out
