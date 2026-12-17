# Proposal

## Why

M2.3 (audit §§5.2 and 7, F05): at `d8dc6bc` plus the uncommitted M2.1–2.2 work, operators can discover and diagnose deployments but must still assemble release commands, local base checks and Buildx targets themselves. The installed autopilot entrypoints support `--validate`, but the host CLI cannot check a selected deployment's configuration with those entrypoints.

## What Changes

- Add `./sitl build <profile>` for the documented local Copter 4.6.3 and PX4 quad-X v1.16.0 recipes, including combined JSBSim by default and both outputs with `--split`. Reuse existing final tags unless explicitly given `--rebuild`.
- For derived autopilot builds, require the exact local firmware base and a compatible builder. Only `--with-base` permits building a missing documented prerequisite. Verify local image IDs and show how to validate, including the explicit SIH export.
- Add `./sitl validate <profile>` with the same single/fleet and combined/split selections as doctor. Run installed autopilot checks in disposable, network-isolated containers using rendered settings and read-only inputs. Check split simulator image presence only; never start physics or claim readiness.
- Keep discovery and doctor observational. Building and installed validation are separate, explicit actions; neither runs automatically as part of the other.

## Capabilities

### New Capabilities

- `operator-image-preparation`: prepare the documented local images for one deployment and check selected installed autopilot configurations before launch.

### Modified Capabilities

None. Reuse existing discovery, local build preflight, configuration and storage contracts without changing them.

## Impact

Extend `sitl`, host helpers and executable tests under `scripts/`, with focused README, design, changelog and DOX updates. Cover `ardupilot`, `px4-sih`, `ardupilot-jsbsim` and `px4-jsbsim`. Builds may fetch upstream dependencies and use disk, build caches and local tags. Validation creates temporary containers only; it does not attach retained volumes or publish ports.

Existing release scripts and direct Docker commands remain available. No arbitrary release or output selection, archive export, registry push, custom overlays, simulator validation mode, lifecycle commands, firmware changes or data migration. While the shared test is active, implementation verification is offline only; this proposal grants no permission for real builds, containers or Docker/WSL changes.
