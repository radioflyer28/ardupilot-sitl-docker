# OpenSpec changes

## Purpose

Keep proposed behavior separate from accepted requirements and current operator instructions.

## Ownership

- `config.yaml` sets project context and artifact rules for the local CLI.
- `changes/<name>/` holds one proposal, design, requirement deltas and implementation checklist.
- `specs/` holds accepted capabilities. `changes/archive/` preserves completed changes.
- Root DOX governs approval, execution, verification and Git operations.

## Local Contracts

- Use the repository's `spec-driven` schema. Track these records alongside the code, not in a standalone store. OpenSpec is not an image or runtime dependency.
- A ready status means the plan exists, not that it is approved or tested. Keep implementation tasks unchecked during planning.
- Update accepted requirements from reviewed deltas at closeout. Preserve archived decisions; propose subsequent changes separately.

## Work Guidance

1. Confirm `openspec context --json` resolves to this checkout. Inspect `openspec list --json` and `openspec list --specs --json` before creating anything. If the workspace or CLI is unavailable, report the blocker rather than initializing or installing it.
2. Use `openspec new change <name>` for a new plan. Follow `openspec instructions <artifact> --change <name> --json` in dependency order. Reuse existing capability paths. For an architecture-only change with no requirement delta, use `skip_specs: true` in the change metadata rather than inventing behavior.
3. Validate and present the plan. After approval, follow the apply instructions and use `todo` for the active step. Check off each `tasks.md` item only when its verification passes.
4. After implementation and the root closeout checks, validate again, run `openspec archive <name>` and inspect the resulting spec and archive diff. Stop on incomplete tasks or conflicting deltas.

## Verification

- Before review and archive: `openspec status --change <name>` and `openspec validate <name> --strict`. Check the required artifacts and scenarios against the proposed scope.
- After archive: `openspec validate --all --strict` and confirm the change is no longer active. CLI validation does not replace regression or qualification evidence.

## Child DOX Index

None. This file governs change, capability and archive directories.
