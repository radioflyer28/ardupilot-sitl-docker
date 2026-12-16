# Proposal

## Why

M1 / F06: ArduPilot's base image omits the optional local JSBSim adapter. At `c43babe`, simulating that omission exposes an uncaught import error during local validation, while external selection still resolves. PX4 SIH catches import errors but exposes a missing module rather than a remedy.

## What Changes

- Check required installed runtime components before optional imports, state preparation or child startup. Explain which deployment is missing and which image to use.
- Distinguish unsupported selections from invalid values and broken installations. Preserve existing internal, external and combined paths where available.

## Capabilities

### New Capabilities

- `runtime-capabilities`: preflight feedback for unavailable dynamics deployments.

### Modified Capabilities

None.

## Impact

Both managed autopilot families, including base and derived image layouts. No new physics dependencies in base images, registry queries, automatic fallback, general capabilities CLI or changes to model qualification.
