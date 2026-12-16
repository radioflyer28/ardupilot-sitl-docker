# Design

## Context

`docker/run-sitl.py` builds the uploader command after launcher startup. Unlike `docker/px4_supervisor.py`, it omits `--autopilot`. The helper's `connect` already ignores mismatches within its deadline.

## Goals / Non-Goals

**Goals:** Correct the caller for direct TCP, MAVProxy and explicit masters. **Non-goals:** new protocol logic, changing the optional standalone CLI or treating heartbeat identity as authentication.

## Decisions

Pass `--autopilot ardupilot` from the ArduPilot supervisor unconditionally, including readiness-only invocations. Reuse the existing filter rather than duplicating it or changing the helper's default. Preserve the initialized-state, ID and ACK gates. Extend the real subprocess fixture in `docker/test_runtime.py` with the required family constants and controlled heartbeat sequences.

## Risks / Trade-offs

Test doubles and existing endpoints with an incorrect family will fail. Correct their identity or endpoint rather than relaxing filtering. Rebuild affected images; rollback uses the previous known image, with its weaker identity check. No data migration.
