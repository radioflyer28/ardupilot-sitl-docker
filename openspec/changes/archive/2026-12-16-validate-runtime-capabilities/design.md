# Design

## Context

`docker/sitl_config.py` imports `jsbsim_adapter` only for local physics. `docker/px4_supervisor.py` imports `px4_jsbsim_runtime` for every non-internal selection, including typos. PX4's integration module imports the shared adapter even in external mode. The derived autopilot and combined stages supply different dependencies.

## Goals / Non-Goals

**Goals:** Report unavailable packaged components at the configuration boundary. **Non-goals:** load the physics venv in the autopilot interpreter, run a physics probe during preflight, or classify firmware support from a tag.

## Decisions

Validate backend and deployment names before importing optional modules. Use explicit per-family requirements checked against the installed helper directory and the existing executable checks. ArduPilot external requires no local adapter. PX4 external needs the integration module, shared helper and startup hook; local adds the local adapter and physics interpreter. Preserve supported custom interpreter paths and virtual environment symlinks.

Prefer inspecting packaged files over an overridable environment flag or duplicate tag manifest. Keep the requirements small and align packaging tests with all four Dockerfiles. Distinguish missing optional support from a broken dependency inside an installed module; do not catch unrelated exceptions as unsupported selections. Exercise a reduced helper tree without the full checkout on the import path.

## Risks / Trade-offs

Presence does not prove firmware support or wheel compatibility. Verify the actual file sets and keep installed-image evidence separate. Rebuild affected images for the diagnostics; prior images remain usable for supported selections. Rollback needs no storage or configuration migration.
