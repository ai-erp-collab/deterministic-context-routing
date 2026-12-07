# Always-read budget

Files read at every start (root and module `AGENTS.md`, `known_issues.md`,
`modules.md`, the latest session entries, the module `INDEX.md` and
`known-issues.md`, rule files such as `CLAUDE.md`) have a line grammar and
a token budget. Checks 18-23 report them:

| Check | Means |
|---|---|
| 18 | a file, or a module's whole start path, is over budget |
| 19 | a line is not an allowed kind for its file (prose, full incident block, history, over-long line, rule in an index) |
| 20 | a rule repeats root `AGENTS.md` (exact copies are removed by `kb fix --safe`) |
| 21 | the latest root `session_state.md` entry holds details of work in one module |
| 22 | a superseded rule wording (replaced by `kb fix --safe`) |
| 23 | root `AGENTS.md` names one module: move the line to that module |

## When

- A check 18-23 issue, or a hook line "... grew by N tokens this session
  and is over budget".
- The session-start line `KB: start path over budget ...`: tell the user;
  repair when they agree, not in the middle of their task.

Never move always-read content by hand. The tool moves it and proves
nothing was lost.

## Procedure

1. `kb budget` shows each file's size and budget and each start path.
2. `kb fix --safe` removes exact duplicates and replaces superseded rules.
3. `kb budget plan` writes `.kb/budget-plan.json`. Each item has a
   proposal: `action` (`move`, `remove`, `keep`), `target`, `keep_line`.
4. For every item with `"decide": true`, edit only `action`, `target`
   and `keep_line`, then set `decide` to false. Typical decisions: which
   module or topic page an entry belongs to; the one-line rule left
   behind (`- [slug](full entry): required handling`); for a moved
   section, the condition in its read line. Keep an item you cannot
   place with `"action": "keep"` and ask the user.
5. `kb budget apply`. Exit 0: applied, it prints the run id and what is
   still open. Exit 1: verification found a lost identifier or block, the
   whole run was undone, the missing items are listed; fix the plan and
   apply again. Exit 2: refused (an open decision, a file changed since
   the plan, or no plan): run `kb budget plan` again.
6. While a file or start path is still over budget, run `kb budget plan`
   again: a second pass proposes what the first one left.
7. A check 22 issue without an automatic fix is a superseded rule inside
   a longer line: replace only that sentence with the wording the issue
   names and keep the rest of the line.
8. If the user rejects the result: `kb undo <run-id>`.

## No-loss contract

Apply only appends to target pages, never overwrites them, and removes a
line only when it is an exact duplicate of text that stays in a file read
earlier, or when every backticked token and upper-case identifier of the
line is still present elsewhere. Every moved block must appear unchanged
in its target. Any failed check undoes the whole run.
