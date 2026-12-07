# Changelog

All notable changes to this repository are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning uses a draft `0.x` scheme until the methodology stabilizes;
backward-incompatible section renumbering or structural changes may still
occur before `1.0.0`.

## [0.7.4-draft] - 2026-12-07

### Changed

- `Templates/project-workspace/`: the `kb` skill's upgrade steps have the
  agent finish the job itself: merge the `.new` files, run `kb fix --safe`
  and `kb check`, repair the always-read budget when it is exceeded, and
  report what changed and how to undo it. Same change as plugin 0.4.1.

## [0.7.3-draft] - 2026-12-07

### Added

- `Templates/project-workspace/`: start-cost control for the files every
  session reads first (workspace format 3). `kb check` gains checks 18-23
  (token budgets per file and per module start path, a line grammar per
  file type, repeated or outdated rules, module detail in root files);
  `kb budget plan` / `apply` moves overflow lines word for word to their
  homes (`knowledge-base/shared/known-issues/`, a module `known-issues.md`)
  and rolls back if any identifier goes missing. Migration 003 adds the
  budget defaults and the empty overflow homes. Sections 12 and 13 (and
  their `uk/` mirrors) describe the contract.

### Fixed

- `kb check` no longer deletes a line written after the health bullet in
  `known_issues.md`.
- `kb upgrade` run by the workspace's own tool finishes in one command
  when it replaces the tool code.

Same changes as plugin 0.4.0.

## [0.7.2-draft] - 2026-11-09

### Changed

- `Templates/project-workspace/`: the skills moved from `skills/` and
  `.codex/skills/kb/` to `.agents/skills/`, which Codex, Cursor, OpenCode,
  Antigravity, and Hermes read as project skills (workspace format 2;
  `kb upgrade` migrates existing workspaces and keeps edited copies for a
  manual merge). Sections 12 and 14 (and their `uk/` mirrors) describe the
  new layout, which agents get hooks, and the manual check for the rest.
  Same changes as plugin 0.3.0, which also adds Codex, Cursor,
  Antigravity, and OpenCode packaging.

## [0.7.1-draft] - 2026-11-09

### Fixed

- Confidence labels agree across the methodology and the starter kit.
  Section 06 already defines `schema-confirmed` and `runtime-confirmed` as
  evidence-layer forms of `confirmed`; section 12 and every
  `Templates/project-workspace/templates/` page and session template now
  say so, so a generated table page (`confidence: schema-confirmed`) no
  longer contradicts its own template.
- `Templates/project-workspace/tools/kb/`: a check no longer leaves the
  git tree dirty (`.gitignore` files for dated reports and machine-local
  `.kb/` data), YAML front matter is not read as links, and the upgrade
  and fix summaries say what actually changed. Same changes as plugin
  0.2.2.
- `uk/README.md` caught up with the English README: status badge, the
  knowledge-base degradation problem, the integrity layer, and the plugin
  Quickstart.

## [0.7.0-draft] - 2026-11-08

### Added

- The knowledge-base integrity layer, named as a problem and a solution.
  `Methodology/sections/03-knowledge-system.md`: "Knowledge-Base
  Degradation" (agents behave differently between sessions, so links,
  indexes, evidence tracking, and duplicate pages decay; prose rules,
  agent self-checks, and manual review do not stop it), "The
  Deterministic Integrity Layer" (code checks mechanical properties on
  agent events, applies only fixes with one correct answer, journals
  every edit, and hands judgment calls to the agent), and "Promotion
  With A Cooldown" (a technique is shared only after its code stayed
  unchanged for a set number of sessions and the user agreed).
- Section 05: shared glossary cards and the lookup-before-asking flow
  (`kb resolve`). Section 07: required `Keys`/`Fields`/`Relations`, one
  page per table, and table-export layout profiles registered once
  (`kb table`, `kb table learn`). Section 08: outline-first reading of
  large files and parser tiers. Section 09: recipes versus owner
  contracts and the ready-solutions index. Section 12: links open by
  path, `tools/kb/` code versus `.kb/` data, `evidence:` in
  `modules.md`, the updated starter tree. Section 13: evidence copied
  with a hash into a registry, checked completeness, the processed rule,
  and the numbered issue queue. Section 14: hooks per agent with a
  fallback, the fix policy, migrating an existing wiki, and upgrading a
  workspace across versions with snapshot, manifest, managed blocks,
  numbered migrations, and rollback.
- `Templates/project-workspace/`: the integrity tool `tools/kb/`, the
  `kb` skill (and its Codex copy), Codex hooks, the glossary-term page
  template, and an upgrade path in `ASSEMBLY.md` for a workspace that
  already exists.
- `Derivatives/01-executive-brief.md` and
  `Derivatives/02-practical-adoption-checklist.md`: the integrity layer
  in the value case and in the adoption steps.
- `README.md`: the degradation problem, the integrity layer, and the
  plugin (0.2.1 or later) as the fastest start.
- Ukrainian translation of all the above under `uk/`.

### Changed

- Evidence files are no longer moved from `raw` to `processed` folders;
  `raw` and `processed` are statuses in the evidence registry
  (sections 03, 04, 06, 07, 12, 13).
- Checking no longer means "change nothing the user did not name": fixes
  with exactly one correct answer are applied automatically, journaled,
  and reversible; everything else is proposed as a numbered issue
  (sections 03, 13, 14).

## [0.6.0-draft] - 2026-09-26

### Added

- `Methodology/sections/08-libraries-and-class-contracts.md`: "Cross-Module
  Rules: Owner API Instead Of Copies" — when one module needs a rule that
  belongs to another, the owner module exposes a small owner API and the
  consumer keeps only an adapter. Includes a procedure step, a worked
  `Alpha`/`Beta` example, the consumer-list check before changing an owner
  API, and failure modes such as an access adapter that fails open.
- `Methodology/sections/10-agentic-workflow-with-superpowers.md`:
  "Cross-Module Work From One Module" — cross-module work starts only from
  a user question (read only) or command (change allowed), follows a fixed
  lookup order (consumer links, named module, module registry, owner
  knowledge base, owner code last), leaves a link in the consumer once the
  rule is taken into work (a plain question leaves none), and
  leaves a two-layer mark in the owner: a cross-module `session_state.md`
  entry that carries over the owner's own next action, plus the owner
  contract page's consumer list and change history.
- `Templates/project-workspace/skills/cross-module-owner-api/SKILL.md`: the
  template's first agent skill, running that procedure; platform-neutral,
  installed during assembly.
- `Templates/project-workspace/templates/session/cross-module-entry.md`
  and a `## Change History` block in the contract-page template.
- Cross-module rules in the template's root and module `AGENTS.md`, a
  skill-install step and check in `ASSEMBLY.md`, and matching updates in
  sections 02 and 12, `Derivatives/02-practical-adoption-checklist.md`,
  and `README.md`.
- Ukrainian translation of all the above under `uk/`.

## [0.5.0-draft] - 2026-07-24

### Added

- `Methodology/sections/02-emergent-capabilities.md` ("What You Get"): a
  7th capability, "Set the Task in Business Words" — a fix, feature,
  extension, or plain question phrased in business vocabulary the module
  concept already has mapped resolves to the right technical objects
  through that map, without the requester needing to already know the
  codebase. Includes one real worked case (a fix) and an explicit boundary
  (unmapped vocabulary still needs knowledge acquisition first).
- `Methodology/sections/11-how-emergent-capabilities-work.md`: matching
  mechanism entry for capability 7 (the module concept's vocabulary map),
  and a "How These Capabilities Relate" note distinguishing it from
  capability 5 — cross-module routing vs. within-module vocabulary
  mapping.
- A 7th bullet in `README.md` and `uk/README.md`'s "What You Get" section
  summarizing the same capability.
- Ukrainian translation of all capability-7 additions across
  `uk/Methodology/sections/02-emergent-capabilities.md`,
  `11-how-emergent-capabilities-work.md`, and the one new cross-reference
  in `05-module-concept-and-language.md`.

### Changed

- `Methodology/sections/05-module-concept-and-language.md`: added a
  Related Notes link forward to capabilities 02/11, since that section
  already defined the underlying module-concept mechanism these build on.

## [0.4.0-draft] - 2026-07-22

### Added

- `Methodology/sections/02-emergent-capabilities.md` ("What You Get"): six
  reader-facing capabilities the method delivers — session continuity,
  cost-free module switching, full module history, single-window access to
  local/shared knowledge, cross-project reuse, and confidence-aware agent
  behavior — plus a shorter bonus block (measured cost savings, fast
  module bootstrap, incidental correctness auditing). Placed early in the
  reading order, right after the problem statement.
- `Methodology/sections/11-how-emergent-capabilities-work.md`: maps each of
  the six capabilities above to the specific mechanism that produces it,
  and to why a flat, always-loaded memory pattern cannot reproduce it.
  Placed after the agentic-workflow section, as a mechanism recap before
  the hands-on workspace-template section.
- A "What You Get" section in `README.md` and `uk/README.md`, summarizing
  the same six capabilities.
- A module-inventory phase (`ASSEMBLY.md` Phase 5) in
  `Templates/project-workspace/ASSEMBLY.md`: a flat, unfiltered per-module
  capture pass inserted between raw-material intake and curation, so
  curation selects from a complete list instead of from raw material
  directly. Documented in `Methodology/sections/12-practical-workspace-template.md`
  under a new "Agent-Delegated Assembly" subsection.

### Changed

- Renumbered every file in `Methodology/sections/` (and its `uk/` mirror)
  from the `02`-`12` range to `03`-`14` to make room for the two new
  sections; `00-preface.md`'s table of contents and reading-path ranges
  updated to match, in both languages.
- `Templates/project-workspace/ASSEMBLY.md`: existing curation and
  verification phases renumbered (5→6, 6→7) and cross-referenced against
  the new inventory phase.

## [0.3.0-draft] - 2026-07-21

### Added

- `Evidence/02-context-mechanism-vs-flat-memory-pattern.md`: a self-run
  comparison of Deterministic Context Routing against the Cline Memory Bank
  pattern (a flat, always-loaded memory set) on three real services, same
  model — completeness, navigation discipline (overread, re-discovery), and
  cost, plus a scaling projection to a larger reference project.
- `Templates/project-workspace/ASSEMBLY.md`: an agent-executable assembly
  guide — hand it to a coding agent to adapt the starter workspace phase by
  phase, checkpointing progress in `session_state.md` and asking the user
  only for the decisions that need one (capability profile, project idea
  confirmation, module boundaries).
- `Templates/project-workspace/AGENTS.md`: a knowledge-base-first retrieval
  rule — resolve the module and read its knowledge-base pages before
  re-reading raw sources or code, then record any recovered fact back into
  the knowledge base.

### Changed

- `README.md`: Quickstart now offers delegating to `ASSEMBLY.md` as an
  alternative to the manual steps.
- `Templates/project-workspace/README.md`: "First Adaptation Pass" reworked
  as "Adapting the Template," offering the `ASSEMBLY.md` guide as the
  primary path.

### Fixed

- `uk/README.md`: the "Curated Knowledge Base" pillar (added to the
  English README's Solution section in 0.2.0-draft) was missing from the
  Ukrainian translation — added.

## [0.2.0-draft] - 2026-07-08

### Added

- `Evidence/`: a new published folder for self-run test reports about the
  methodology, distinct from `Derivatives/` (which is generated from the
  methodology text rather than testing it). First entry: a cross-framework
  case study testing routing, confidence labels, session state, and
  curation on a second agent product (Hermes Agent, Nous Research) in a
  non-ERP domain.
- `uk/`: complete Ukrainian-language translation of the methodology
  sections, `Derivatives/`, and `README.md`, with a language-switch link
  added to the top of the English README.
- A fourth "Curated Knowledge Base" pillar in the README's Solution
  section, naming the curation step that was previously only implicit in
  the diagram and the Quickstart.

### Changed

- Hero diagram redesigned as a theme-adaptive (light/dark) three-panel
  methodology overview (Deterministic Routing / Layered Memory System /
  Agent Engine & Gates), replacing the original single-file flow diagram.
- README's "In Good Company" and "Grounded In" sections updated to
  reference the new cross-framework case study instead of stating the
  methodology "hasn't been independently evaluated by a third party."

## [0.1.0-draft] - 2026-07-04

### Added

- Initial public release of the Deterministic Context Routing methodology:
  13 sections covering the knowledge system, module concept, knowledge
  acquisition, table and library contracts, usage flows, the agentic
  workflow, the practical workspace template, the KB curator workflow, and
  the adoption bootstrap and template audit.
- `Derivatives/`: executive brief, practical adoption checklist, and public
  article outline.
- `Templates/project-workspace/`: copyable starter workspace, including
  root rules, module registry, session-state template, and wiki/workflow
  templates.
- `Templates/section-contract.md` and `Templates/section-dod.md`: the
  authoring standard every methodology section is written against.
- Licensing: Business Source License 1.1 with an Additional Use Grant for
  small, non-commercial, and educational use, converting to MIT on
  2030-07-03.
