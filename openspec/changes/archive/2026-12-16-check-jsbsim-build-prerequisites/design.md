# Design

## Context

`Dockerfile.jsbsim` and `Dockerfile.px4-jsbsim` derive the autopilot and combined stages from configurable images. The simulator-only stage does not require either local autopilot image. The README and PX4 guide intentionally select different PX4 base repositories.

## Goals / Non-Goals

**Goals:** Catch local prerequisite errors in the documented build path. **Non-goals:** guarantee a successful build, support arbitrary remote builders, or prevent direct Dockerfile invocation.

## Decisions

Add `scripts/check-jsbsim-base.sh <ardupilot-jsbsim|px4-jsbsim> <base-image>` using Bash and Docker CLI only. Require an explicit nonempty reference rather than duplicating version defaults. Bind each documented base once, then use the same quoted value in preflight and the appropriate `ARDUPILOT_IMAGE` or `PX4_IMAGE` argument. Chain dependent steps with `&&`. Do not gate simulator-only builds on autopilot images.

Inspect `docker context show`, `docker version` including server, `docker buildx version` and `docker buildx inspect` without bootstrap. Check the selected builder's driver and endpoint against the active local context. Buildx v0.38.1 here rejects `inspect --format`; test the actual plain output including node sections. Treat unknown output or conflicting endpoints as unverified, not success. Use `docker image inspect` with the exact reference; distinguish a missing-image response from permissions and other errors. Preserve relevant errors without dumping credentials or environment variables.

## Risks / Trade-offs

Nonstandard builders may work but cannot be certified by this local-only check. Explain the limitation and leave manual Buildx workflows available. A positive result is point-in-time, not an image compatibility guarantee. Rollback removes the helper invocation and restores manual checks without touching tags or builder selection.
