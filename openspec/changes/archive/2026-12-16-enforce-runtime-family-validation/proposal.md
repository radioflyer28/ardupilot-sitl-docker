# Proposal

## Why

M1 / F03: At `c43babe`, ArduPilot's managed initializer checks system and component IDs but accepts a valid heartbeat from another autopilot family. PX4 already requests family filtering.

## What Changes

- Require an initialized ArduPilot heartbeat before managed ArduPilot uploads or readiness, with or without plans and with any supported endpoint.
- Exercise the actual supervisor command and the failure path, not just the helper filter.

## Capabilities

### New Capabilities

- `managed-initialization`: identity required before managed uploads and readiness.

### Modified Capabilities

None.

## Impact

ArduPilot internal and both JSBSim deployments. Mismatched endpoints will time out instead of appearing ready. No changes to standalone uploader defaults, PX4 selection, transports, ports or ongoing health semantics.
