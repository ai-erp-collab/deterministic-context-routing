# Known Issues

One line per recurring workspace or platform problem: `- [slug](full entry): required handling`.
Module problems go to the module `known-issues.md`.

## Workspace tooling ([full](knowledge-base/shared/known-issues/workspace-tooling.md))

- [encoding-or-file-format-risk](knowledge-base/shared/known-issues/workspace-tooling.md#encoding-or-file-format-risk): Inspect encoding and file format before changing the file. Preserve the project's declared encoding and record any recovery.
- [session-state-overread](knowledge-base/shared/known-issues/workspace-tooling.md#session-state-overread): Read only the latest session entry by default. Treat older entries as history, not current instruction.
