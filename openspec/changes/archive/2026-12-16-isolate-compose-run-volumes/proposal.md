# Proposal

## Why

M1 / F01: At `a32afe6`, all six base Compose files default to the checkout's project name. After PX4 SIH initializes `run/` in the shared volume, PX4 JSBSim treats the volume itself as its run root and correctly refuses to claim it.

## What Changes

- **BREAKING**: With no project override, each base deployment selects a stable project instead of the checkout directory name. This changes which containers, networks and retained volumes commands such as `up`, `logs` and `down` target.
- Separate ArduPilot internal, ArduCopter JSBSim combined and split, PX4 SIH, and PX4 JSBSim combined and split. Include both split physics volumes. Keep overlays in the base deployment's project.
- Keep explicit project selection and existing volume keys. Document how to locate and reuse a matching legacy project without deleting or moving data.
- Check resolved project and volume names in the existing host-only Compose checks.

## Capabilities

### New Capabilities

- `compose-run-storage`: Default deployment isolation, stable run storage and explicit selection of retained projects.

### Modified Capabilities

None.

## Impact

The six base Compose files, configuration checks, operator examples and upgrade guidance are affected. Existing explicit `-p` commands keep targeting the same resources. Checkouts sharing an engine will need different project overrides for independent runs of the same deployment.

No automatic migration, new runtime dependencies, firmware or image changes, mount layout changes, relaxed ownership checks, new resume support or host port changes. Separate projects do not make overlapping ports available concurrently.
