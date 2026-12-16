# Proposal

## Why

M1 / F07: At `c43babe`, ArduPilot's JSBSim preview can report `params: []` even though launch appends a mandatory layer and resolves the simulator address. PX4 JSBSim validation cannot yet show the physics instance or model-derived parameters that appear at launch.

## What Changes

- Extend existing JSBSim JSON reports with the phase, generated settings and values deferred until launch. Preserve existing keys, filenames and command behavior.
- Make the launch report reflect the actual parameter sources and resolved values used by the supervisor. Keep previews side-effect-free.

## Capabilities

### New Capabilities

- `runtime-configuration-reporting`: distinguish known, generated and deferred JSBSim configuration across preview and launch.

### Modified Capabilities

None.

## Impact

Combined and split deployments for both families. No additional snapshots, state retention changes, changes to physics parameters or ordering, new PX4 CLI or promise to capture every firmware parameter.
