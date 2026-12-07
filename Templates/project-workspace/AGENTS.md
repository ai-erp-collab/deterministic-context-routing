# Workspace Rules

- Read `known_issues.md` before non-trivial work.
- Read `modules.md` to resolve module names, aliases, paths, wiki roots, source roots, and artifact roots.
- If the active module is unclear, ask which module to use.
- If no module is explicitly requested, continue with the last active module named in root `session_state.md`.
- Read the active module `AGENTS.md` before non-trivial work.
- Read only the latest entry in the active module `session_state.md`: stop at the first line that exactly equals `<!-- AGENT-SESSION-STOP -->`.
- Answer questions about the project from the curated knowledge base first: resolve the module, read `knowledge-base/modules/<module>/INDEX.md`, then the relevant concept, contract, or table pages — before re-reading raw sources or code.
- Descend to raw sources or code only when the knowledge base lacks the needed fact; after answering, record the recovered fact in the knowledge base.
- Keep module-specific durable knowledge in `knowledge-base/modules/<module>`.
- Keep reusable platform or cross-module knowledge in `knowledge-base/shared`.
- Keep raw source artifacts separate from curated knowledge.
- Work on one task or knowledge page at a time.
- Work in one active module. Reach into another module only when the user asks about it (read only) or commands a change there; then follow the `cross-module-owner-api` skill (`.agents/skills/cross-module-owner-api/SKILL.md`).
- Never copy another module's rule into the active module; call its owner API. Every write into another module leaves a mark in that module (contract page change history and a cross-module `session_state.md` entry).
- Update the active module `session_state.md` after every non-conversational task.
- After a task in one module, the root `session_state.md` entry is only its heading and `Last active module`; the details go to the module `session_state.md`.
- When full automated testing is impossible, document static checks and remaining runtime assumptions.
- Keep `session_state.md` even when Git exists; Git records file history, while session state records task intent, evidence, assumptions, verification, and next action.
<!-- kb:begin -->
- Read source files larger than 50 KB through `python tools/kb/kb.py outline <file>`, not directly.
- Before closing a session, run `python tools/kb/kb.py check --changed <files you changed>` and resolve what it lists with the `kb` skill (`.agents/skills/kb/SKILL.md`).
- Write a recurring problem as one line `- [slug](full entry): required handling` in `known_issues.md` (module problems: the module `known-issues.md`); the full entry goes to `knowledge-base/shared/known-issues/` or the module `known-issues/` folder.
- A module `INDEX.md` holds only page lines `- [title](page): question it answers; ids: ...` or ``- `page`: question``; rules and prose go to topic pages.
<!-- kb:end -->

## Project-Specific Rules

- Capability profile:
  - Git: define whether `git status`, `git diff`, and recent history may be used, or state that Git is unavailable.
  - Compiler/build: define exact commands when available, or state that compiler/build verification is unavailable.
  - Automated tests: define exact commands and reliable scope, or state that tests are unavailable or incomplete.
  - Runtime access: define local or target-environment checks, or state that runtime behavior must be marked runtime-unverified.
  - Static/guardrail checks: define required scans and commands.
- Example: define privacy, data access, encoding, or deployment constraints here.

## Bootstrap Note

- Root `idea.md` and each module `idea.md` are one-time starting inputs. Use one when the user asks you to bootstrap the project or a module from an idea, then move durable meaning into `modules.md`, module concepts, wiki pages, plans, and session state.
