# Proposal

## Why

M1 / F02: At `c43babe`, the PX4 SIH release command names an image for the requested model, but the image runtime stage and Compose each independently default to `sihsim_quadx`. An operator can therefore select an airplane image and unknowingly launch quad-X.

## What Changes

- Keep `scripts/build-px4-sih-image.sh <model> <version-or-ref>` and its tag and archive conventions. Store the requested SIH model as the rebuilt image's runtime default, without changing how firmware is compiled.
- Make Compose defer to that default when `MODEL` is unset or empty. Keep explicit runtime overrides and the quad-X fallback.
- Test the release command, runtime stage, Compose environment and wrapper together at their boundaries. Explain how to use older images safely.

## Capabilities

### New Capabilities

- `px4-sih-model-selection`: Model-specific image defaults and override precedence for direct and Compose SIH runs.

### Modified Capabilities

None. The existing `compose-run-storage` contract is unchanged.

## Impact

Affects `Dockerfile.px4-sih`, `compose.px4-sih.yml`, host checks, and operator documentation. Rebuilt non-quad images will select a different default than before. Existing images do not change; use an explicit `MODEL` until rebuilt. A corrected image also needs updated Compose configuration or an explicit override.

No release-only tag migration, new firmware targets, model qualification claims, JSBSim changes, or changes to networking, retained storage or resume behavior.
