# Proposal

## Why

M1 / F05: At `c43babe`, the README checks local image presence, but detailed derived-build examples can still let Buildx attempt a registry lookup for a missing local prerequisite. A registry authorization message can mask the actual problem.

## What Changes

- Add a read-only preflight command to the documented ArduCopter and PX4 combined and split autopilot builds. Check the active engine, context, builder and exact base reference before Buildx.
- Distinguish missing tools, engine access, unsuitable builders, missing images and other inspection errors. Show a concrete build or load recovery path.

## Capabilities

### New Capabilities

- `local-build-preflight`: diagnostic checks for derived builds using the local engine's image store.

### Modified Capabilities

None.

## Impact

New optional host helper and mock tests, README and both JSBSim guides. Raw Buildx remains available. No automatic build, bootstrap, login, pull, load, push, tag change or engine configuration; no unified CLI in this change.
