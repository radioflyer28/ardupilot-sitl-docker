# Design

## Context

The discovery catalog maps four profiles to six base files. `compose.sitl.yml` describes three vehicles even when the operator wants only `sitl-0`. The README explicitly separates `sitl-copter` and `sitl-fleet`. Its combined ArduCopter JSBSim example also overrides the base project name. Split examples use the base defaults. F01 isolates direct defaults, but an explicit override can still point at another deployment's network or retained data.

`docker/run_state.py` protects the contents of a run root. It cannot tell a host operator which project is safe to stop. Conversely Docker labels cannot establish the state of the files within a volume. Keep those checks separate.

## Goals / Non-Goals

**Goals:** Keep the CLI optional, choose a single target before any action, protect direct deployments and preserve enough engine metadata for inspection and teardown after the launch shell is gone. Reuse the existing images, Compose services and health checks. Provide recovery commands that repeat the layout and project.

**Non-goals:** No global project browser, restart command, continuous log streaming, state database, alternate model overlays, generic Compose passthrough, automatic repair or ownership transfer. No changes to the simulator, autopilot, storage format, client protocols or deployment defaults for direct users.

## Decisions

### One target throughout the command

Extend root `sitl` with shared lifecycle parsing. In `scripts/`, build an immutable target from `selection()`, the CLI project table in the delta, and the resolved checkout. Validate project names against `[a-z0-9][a-z0-9_-]*`; reject explicit empty values. Never normalize a name into a different target. Resolve the effective Docker endpoint once, respect exported endpoint/context selection and fail on detected changes. Report context and project before writes without printing credentials. Print shell-safe follow-ups including `-p` even when the project was implicit.

For `up` use the checkout as the working directory, explicit base file, `-p`, `--env-file /dev/null`, and a CLI-only temporary override. Preserve service `env.list` and exported interpolation, not ambient Compose file, profile, orphan removal or scaling settings. Use argument arrays. Keep lifecycle-specific deadlines separate from the shared five-second metadata helper. Other commands use the static layout contract and actual Docker metadata, **not** a fresh Compose render: a missing SIH image export, changed ports, removed local tag or missing bind input must not block shutdown.

### Verify the entire project before acting

Create a temporary JSON Compose override with versioned project-owned labels (for example `org.sitl.cli.*`) on services, default network and all declared named volumes. Include project, profile, layout, a hash of the canonical checkout path and resource role (service, network or volume key). Give the new service containers a common unique launch ID. Persistent volume identity must survive subsequent launches, so it does not depend on that ID. Label all declared volumes because Compose may provision unused fleet volumes even for a single vehicle. Keep base files and Dockerfiles unchanged; embedding a marker there would also mark independent automation. Delete temporary host files on every exit.

Collect all project resources, including stopped containers, by exact Compose project metadata and check expected names independently for collisions without labels. Include the default network, consumers of the prospective volumes and network attachments outside the project. Check CLI labels against Compose labels, actual service identities, expected network and mount sources, targets and read-only flags. Allow only the selected service subset, one container per role, from one launch. Treat missing members differently from contradictory evidence. Missing members permit inspection and targeted cleanup of verified remnants; unexpected or ambiguous members block mutation. Fail closed on a malformed response or an inaccessible engine. Never print unverified logs or treat inspection failure as absence.

Inspect before the first write and recheck before subsequent mutations. Address existing containers and networks only by verified full IDs. Abort on changes rather than resolving replacements by name. Avoid project-wide `compose down`, `--remove-orphans`, forced removal and volume deletion. No last-project file, label repair or automatic adoption. These checks prevent operator mistakes, not a Docker administrator from impersonating another operator.

### Create, verify, start and observe

1. Preflight Compose creation features, render the effective layout and verify services, image references, named mounts, ports and expected read-only inputs. Reuse M2.2 input checks and M2.3 local image checks. Require explicit SIH selection, all selected local images and verifiable bind sources. No validator, port reservation or client traffic. Refuse if any project containers or leftover network exist; direct operators to inspection and explicit teardown. Matching, unused retained volumes are allowed.
2. Use Compose `create --no-build --pull never --no-recreate` with explicit selected service names. Disable implicit host path creation for PX4 binds in the override. Check the merged configuration before use. Unlike a single `compose up --wait`, staged creation lets the CLI verify launch IDs, images by ID, actual mounts and resource ownership **before** starting any process. Do not start a pre-existing or substituted container. Preserve `init`, configured stop grace and dependency semantics.
3. Start by full ID, physics before its vehicle, then observe state and health under a monotonic deadline (proposed 180 seconds for startup, including the 65/90-second health start periods). Use bounded subprocess calls and stop waiting on terminal failure. All selected autopilots must be running and Docker-healthy. Split physics must be running; it has no independent readiness guarantee. Do not infer readiness from logs or a port. Preserve the existing family-specific initializer and supervisor checks.
4. Inspect actual published bindings. For ArduPilot show each TCP endpoint and one-client guidance. For PX4 show the UDP destination requiring client heartbeats. Report wildcard publications as bindings with a reachable host-address instruction, not a literal destination or a guarantee of LAN connectivity. No connection recommendation on incomplete startup. On error, interruption or timeout, identify known remaining resources and suggest matching `status`, `logs` and `down` commands. Never roll back by destroying an uncertain project.

### Inspect, retire and locate retained data

- `status` uses the same readiness predicate as startup. Display every expected service including stopped, absent, starting and unhealthy states. Separate absent evidence from inspection failure. `logs` reads bounded snapshots by ID, preserving both output streams with service labels. A complete snapshot can succeed for stopped containers. Do not dump inspect environments or unrelated logs.
- `stop` skips already stopped services. Use Docker stop with the configured grace (20 seconds for vehicles, 10 for physics), verify termination and stop the vehicle before its simulator. Docker may terminate a process after its grace period; never issue a separate force kill. `down` additionally removes only verified nonrunning containers without volume flags, then the verified unused network by ID. Recheck postconditions, report partial progress and never broaden the scope after failure. A stopped deployment needs `down` before a new `up`; no implicit restart or reconfiguration.
- `runs` joins expected roles to actual named volumes and container references. Report vehicle roots `/home/ardupilot/runs`, `/artifacts/run` (SIH volume mounted at `/artifacts`) or `/home/px4/runs`. Report split `/physics` once, written by physics and shared read-only with the vehicle. Distinguish unused provisioning from runs. Never read mountpoints, inspect file contents, invoke helpers or imply that a volume contains valid history. Reusing verified storage honors existing fresh/resume settings; fresh can archive old `work/`. F09 remains separate.

## Risks / Trade-offs

- **Shared engine races:** Docker provides no transaction across inventory and creation. Use unique project names for simultaneous jobs, serialize writers to a project, recheck resources and refuse uncertain targets. CLI ownership is scoped to a checkout and project, not a user account. Two people using the same checkout and project share that scope.
- **Compose differences:** Feature checks and fakes cannot establish real label merging, `create` behavior, engine health or signal handling. Require separate opt-in qualification before claiming live support. Do not fall back to a less restrictive command.
- **Failed partial creation:** A conservative refusal may require manual inspection with the original tools. Report what is known without advising deletion of volumes, daemon resets or automatic adoption.

## Migration Plan

No migration. Direct deployments remain managed by their original commands, even if they use the README names. Choose a distinct `-p` for CLI use when a project or its storage already exists. Keep using that name and checkout for the lifetime of the retained storage. Before moving the checkout or rolling back, use the same CLI selection to retire active resources if desired; preserve named volumes. Removing the CLI additions does not disable the images or direct commands, erase ownership labels or convert retained data. Use verified direct Docker tools for manual recovery if the original checkout is unavailable.
