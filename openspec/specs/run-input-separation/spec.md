# run-input-separation Specification

## Purpose

Keep configuration and selected plan files available throughout validation and managed run preparation.

## Requirements

### Requirement: Reject inputs inside managed state before claiming storage

Managed preflight and launch SHALL fail with an actionable path error if the resolved configuration directory or any selected mission, fence or rally file equals or lies below the resolved run root. The failure SHALL precede changes to managed storage and child startup.

#### Scenario: Same configuration and run directory
- **WHEN** PX4 validation uses one directory for both roles with no selected plans
- **THEN** validation fails without creating a lock, marker, status or work tree

#### Scenario: Alias into managed storage
- **WHEN** an absolute path, a relative path containing `..` or a symlink resolves a selected plan into `work`, `tmp` or `history` under the run root
- **THEN** launch fails before archiving, deleting or replacing any existing files, including on a marked root

#### Scenario: Independent inputs
- **WHEN** otherwise valid inputs resolve outside the run root, including in a sibling directory with a similar name
- **THEN** validation accepts the layout without preparing a run or starting firmware
