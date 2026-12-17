# Design

## Context

See `proposal.md` and `specs/operator-discovery/spec.md`. At `d8dc6bc`, `.github/check-compose.py` renders six base files without an implicit `.env`. Its placeholder SIH image is a test fixture, not an operator default. `scripts/check-jsbsim-base.sh` checks a builder and a base tag, neither of which is necessary to inspect a prebuilt runtime.

## Goals / Non-Goals

**Goals:** Share one profile-to-deployment mapping across both commands. Keep image selection authoritative in Compose and availability authoritative in the selected Docker engine.

**Non-Goals:** No alternative runtime configuration parser, stored current project, alternate Compose files, model overlays, automatic repair, machine-readable output contract or container execution. Do not infer firmware features from tags or IDs.

## Decisions

### One host entrypoint and a small offline catalog

Use an executable root `sitl` with a Python 3 standard-library argument parser. Keep the host discovery logic under `scripts/` and locate files relative to the entrypoint, not the caller's working directory. Avoid package installation and a shell dispatch layer. Do not import CI code or container helpers. Keep help, invalid input and profile listing independent of Docker. Start with plain human-readable output and no optional selectors.

| Logical profile | Deployment | Base Compose file | Services |
| --- | --- | --- | --- |
| `ardupilot` | internal | `compose.sitl.yml` | `sitl-0` alone; fleet adds `sitl-1`, `sitl-2` |
| `ardupilot-jsbsim` | combined (default) | `compose.jsbsim.yml` | `sitl` |
| `ardupilot-jsbsim` | split | `compose.jsbsim-split.yml` | `sitl`, `physics` |
| `px4-sih` | internal | `compose.px4-sih.yml` | `px4` |
| `px4-jsbsim` | combined (default) | `compose.px4-jsbsim.yml` | `px4` |
| `px4-jsbsim` | split | `compose.px4-jsbsim-split.yml` | `px4`, `physics` |

The catalog describes operator choices, not six separate profiles. Glob discovery would include overlays and cannot explain the single-vehicle selection. Check the catalog against real Compose renders in host CI instead of parsing YAML offline.

### Resolve image selections with Compose

Report the context from `docker context show`. From the checkout root, render each base with `docker compose --env-file /dev/null -f <file> config --format json`. Read only service names and image references for output. Use argument arrays and the active Docker environment; never switch contexts. Keep the base file's explicit `env_file: env.list` intact. State that discovery uses exported values, not implicit `.env` interpolation. Direct Compose users keep their existing behavior.

Skip the SIH render if `PX4_SIH_IMAGE` is empty or absent: Compose would reject it before producing a service list. Show the suggested export separately from selected references. Do not substitute the CI placeholder or a historical qualification tag. Treat any other render failure, unexpected service set or absent image field as an incomplete check. Never print the full rendered environment.

### Report evidence, not readiness

Inspect each distinct reference once per invocation using `docker image inspect --format '{{.Id}}' -- <reference>` and associate the result with every selecting service. Do not enumerate unrelated images. Include split physics even when the autopilot tag is absent. No Buildx check: installed images can be inspected even if this host cannot build them.

Use the same conservative absence distinction as the existing base check. Only a confirmed missing image means `missing`. Missing tools, timeouts, permissions, daemon failures, malformed output and unfamiliar diagnostics are errors, not evidence of absence. Bound subprocess waits and avoid repeated calls after a global failure. Preserve independent rows on per-image or per-file failures. Keep inventory on stdout and actionable errors on stderr.

An inventory is a report, not a readiness gate. Expected gaps do not make the command fail; failed checks do. Future build or launch commands must not treat exit 0 as proof that prerequisites are satisfied.

## Risks / Trade-offs

- Catalog drift → compare all service selections with the six rendered bases and test both JSBSim layouts independently.
- Export-only interpolation can differ from a user's implicit `.env` → disclose this in help and inventory, and show how to export an override. Never change existing Compose commands or user files.
- Docker error wording varies → use recording fakes for both known missing-image messages and unknown failures; prefer `unknown` over an incorrect claim of absence.
- A local image may be stale or incompatible → label results as local presence only. Leave actual capability validation to existing managed preflight.

## Migration Plan

Add the entrypoint and its LF rule together. Document the Python and Compose prerequisites for these commands only. Keep the existing quick start and direct scripts usable. Rollback is to use the original documented commands or revert the additive CLI change; no state, image, project or volume migration is needed.
