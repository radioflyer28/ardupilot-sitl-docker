# Proposal

## Why

M1 / F04: At `c43babe`, `docker/px4_supervisor.py --validate` succeeds when `SITL_CONFIG_DIR` equals the run root. A fresh start can subsequently move or clear selected inputs before they are consumed.

## What Changes

- Reject PX4 configuration directories and selected mission, fence and rally inputs resolving at or beneath the managed run root before claiming it.
- Use the same resolved-path rule for validation and launch. Preserve ArduPilot's existing input checks and stricter JSBSim catalog checks.

## Capabilities

### New Capabilities

- `run-input-separation`: protect read-only inputs from managed storage preparation.

### Modified Capabilities

None. Compose project selection is independent of path validation.

## Impact

PX4 SIH and combined/split JSBSim, plus shared validation code and host tests. Previously accepted unsafe layouts must move inputs outside the run tree. No automatic migration, storage cleanup or changes to fresh/resume support.
