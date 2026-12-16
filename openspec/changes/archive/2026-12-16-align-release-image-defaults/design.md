# Design

## Context

The builder selects `WAF_TARGET` or iterates `WAF_ALL_TARGETS`. `scripts/build-release-image.sh` sets the former. The runtime Dockerfile currently injects Copter/quad even for raw single-target builds. In `docker/sitl_config.py`, `parser` defaults to Copter and the resolver already uses merged vehicle metadata when `FRAME` is absent.

## Goals / Non-Goals

**Goals:** Correct managed defaults at the common resolution boundary, not just in a release script. **Non-goals:** infer intent from renamed tags, invent cross-release frame aliases or change a user's explicit `env.list`.

## Decisions

Carry the effective builder target list into the runtime as small image-owned metadata outside the external checkout, written from the same selection used for Waf and copied from the builder. Do not repeat the selection rules in both stages. Remove the unconditional image vehicle/frame values that mask this information. Preserve CLI and environment overrides, including explicitly supplied Copter settings.

For one standard target, map `copter`, `plane`, `rover`, `sub` to `ArduCopter`, `ArduPlane`, `Rover`, `ArduSub`. With no explicit frame, let existing vehicle metadata resolve it. Current reference metadata gives `quad`, `plane`, `rover` and `vectored`; do not hard-code those as universal release facts. Keep bundle merging and executable validation. A single entry in `WAF_ALL_TARGETS` follows the same rule. Keep Copter/quad for standard multi-target images and compatibility for older images or source fixtures without build metadata. Do not guess alternatives for custom multi-target lists lacking Copter.

Prefer a builder record over scanning binaries, which can include incidental outputs, or setting defaults only in the release helper, which misses direct Dockerfile builds. `env.list` and the fleet examples intentionally select Copter; explain how to omit or override both fields for other vehicles.

## Risks / Trade-offs

Consumers inspecting raw `Config.Env` may no longer see fixed vehicle/frame values. Document the managed preview as the authoritative selection. Rebuild for corrected defaults; use explicit vehicle and frame with older images or during rollback. Keep incompatible runs in separate storage. No volume migration is needed.
