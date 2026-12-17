# Design

## Context

M2.1 supplies the `sitl` parser, offline catalog, bounded Docker calls, Compose rendering and image inspection. `scripts/check-jsbsim-base.sh` is a separate public build check that requires a specific base. This change diagnoses a host or one deployment without assuming a build or altering an existing project.

## Goals / Non-Goals

**Goals:** Give an operator a short explanation of what failed, what was not checked and what to inspect next. Make the report useful even when the Docker client or server is unavailable.

**Non-goals:** No remediation mode, live container validation, configuration parser inside the host CLI, alternate Compose overlays, remote filesystem inspection, Windows administration, port reservation, network reachability test or guarantee of sufficient firmware build space. Do not change `images` exit codes or introduce a persistent profile selection.

## Decisions

### One command, two scopes

Use `./sitl doctor [<profile>] [--fleet | --split]`. Validate the profile and flag combination before any checks. Use the checkout root regardless of the caller's directory. Select services from the existing catalog; do not infer the deployment from a tag, active container or last run.

| Check | General | Selected profile |
| --- | --- | --- |
| Docker CLI, context, reachable Linux server, Compose with wait support | Required | Required |
| Compose renders and runtime images | Advisory inventory across six bases | Required for chosen layout and services only |
| Host configuration inputs | Not selected | Required for applicable local inputs |
| Published endpoints | Not selected | Passive advisories only |
| Buildx, builder, archive tools, optional client, host storage | Advisory | Advisory |

Use `PASS`, `WARN`, `FAIL` and `SKIP` with a short reason and a next step for each problem. Show counts and the scope. A required unknown is a failure; checks blocked by an already reported failure are skipped, not additional missing prerequisites. Exit 0 for no required failures, 1 for required failures and 2 for usage errors. Keep normal output on stdout, failures and usage on stderr. No `ready` or `flight-qualified` result.

### Share evidence, not formatted text

Keep host diagnostics in `scripts/` with a small result representation and an explicit check order. Extract a reusable render function from `service_images` and a common inventory iterator from M2.1 only where needed. Reuse the bounded command runner, service-set checks, exported-variable semantics, SIH suggestion and exact image classification. Do not shell out to `./sitl images` and scrape text. Cache results per reference for this invocation only. Report errors by stage; omit full environment dumps, unrelated container details and endpoint credentials.

### Diagnose connection failures before dependent checks

- Identify the running Python and Linux distribution using host metadata. Use kernel and distribution hints for WSL, not proof of Docker Desktop integration. Distinguish missing CLI, context lookup failure, unreachable or permission-denied endpoint, invalid response and non-Linux engine. Check client and server information separately using Docker version output.
- Report the active context and whether an override selects the endpoint. Use narrow, read-only context metadata as needed. Only diagnose a missing local socket if that socket is actually selected. A non-default context is not inherently wrong. Recommend comparing the intended engine and context in the same shell, not switching automatically.
- Check Compose availability and `--wait` via version and help output only, not a trial startup. Skip dependent operations after global failures. Reuse short subprocess timeouts; never retry every image against an unavailable server.
- On WSL, provide a short README checklist for comparing Windows engine status with access inside this distribution, inspecting the selected endpoint and checking Docker Desktop's per-distro integration status. Do not prescribe applying settings or restarting services during shared use.

### Keep build and host advice nonblocking

Report Buildx availability and existing builder name, driver, endpoint and status from plain `docker buildx inspect`, never `--bootstrap`. Mirror F05's conservative single running `docker` node criterion for local base visibility and test agreement using equivalent fixtures. Do not require a base tag, invoke a build or change the independent Bash helper. Leave exact build dependency resolution to M2.3.

Check `zstd` for archive workflows and `mavproxy.py` as an optional client via PATH, not package imports or installation. Inspect `.buildx-cache` (including the PX4 subdirectory), `dist/images` and `artifacts` relative to the checkout, respecting `CACHE_DIR` and `OUTPUT_DIR` for build paths. For absent destinations, check the nearest existing parent without creating anything. Report available bytes and apparent write access; warn on full, invalid or inaccessible paths. Do not conflate host space with Docker's VM or volume capacity. Avoid an arbitrary minimum based on one firmware version.

### Scope inputs and ports to selected services

Use the rendered project, service names, bind mounts and published ports. The internal ArduPilot base uses `env.list`; PX4 bases bind `./configs/examples` read-only at `/configs`. Check applicable host paths for existence, expected kind and readability. For PX4, map selected `MISSION_FILE`, `FENCE_FILE` and `RALLY_FILE` through the rendered config mount. Only check files demonstrably inside that mapping; report unmappable container-only paths as unverified rather than reading arbitrary host paths. Do not parse plan contents. Named volumes and remote daemon filesystems are not local paths. Explicitly report unavailable host evidence; a known remote engine cannot establish a required remote bind from the workstation.

For ports, compare only selected published address, host port and protocol against existing Docker publication metadata and, on a local Linux host, passive socket information when available. Use only narrow read-only listings; no process attribution, remote host queries beyond the selected Docker API, bind attempts, client connections or packets to SITL. Account for wildcard and explicit addresses, TCP versus UDP and shared project use. Report overlap as a potential conflict, not an instruction to stop a workload. Never claim a port is free. WSL cannot see all Windows listeners; remote contexts must not be compared with local sockets. Label partial or unavailable evidence. Preserve explicit LAN bindings without firewall prerequisites.

## Risks / Trade-offs

- Tool versions and error text vary → test missing, malformed, timed-out and inaccessible responses. Never infer absence from a failed inspection.
- Passive evidence can be stale or incomplete → state the observation boundary and keep it advisory. No attempt to free a port or interrupt another user's test.
- Shared discovery changes could alter M2.1 → run its unchanged command contract tests and check inspection counts and `.env` isolation.

## Migration Plan

No state migration or new dependency. Keep existing commands usable and roll back by reverting the additive command and its documentation. During the shared long-running test, use recording fakes, offline fixtures and static checks only. No restart of Docker Desktop, Docker daemons or WSL, no live engine checks, and no changes to other workloads.
