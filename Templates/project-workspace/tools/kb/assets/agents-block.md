<!-- kb:begin -->
- Read source files larger than 50 KB through `python tools/kb/kb.py outline <file>`, not directly.
- Before closing a session, run `python tools/kb/kb.py check --changed <files you changed>` and resolve what it lists with the `kb` skill (`.agents/skills/kb/SKILL.md`).
- Write a recurring problem as one line `- [slug](full entry): required handling` in `known_issues.md` (module problems: the module `known-issues.md`); the full entry goes to `knowledge-base/shared/known-issues/` or the module `known-issues/` folder.
- A module `INDEX.md` holds only page lines `- [title](page): question it answers; ids: ...` or ``- `page`: question``; rules and prose go to topic pages.
<!-- kb:end -->
