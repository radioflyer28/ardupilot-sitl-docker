# operator-deployment-lifecycle Specification

## Purpose

Let operators control a selected SITL deployment and locate its retained storage without taking over simulations started by other tools or requiring those tools to use the CLI.

## Requirements

### Requirement: Select a deployment explicitly on every command

`./sitl up`, `status`, `logs`, `stop`, `down` and `runs` SHALL each require one discovery profile. `--fleet` SHALL select all three internal ArduPilot vehicles, `--split` both services of either JSBSim profile. Otherwise select one vehicle or the combined layout. The CLI SHALL NOT remember or infer a previous selection. Help SHALL work offline; invalid usage SHALL exit 2 before Docker access.

#### Scenario: Repeat a selection
- **WHEN** an operator uses `up ardupilot --fleet -p lab` and later requests `status ardupilot` with no exported project
- **THEN** status targets the default single vehicle, not `lab`, and the original command reports how to address the fleet again

#### Scenario: Missing or incompatible selection
- **WHEN** a profile is missing or unknown, `--fleet` is used outside `ardupilot`, `--split` is used outside JSBSim, or a destructive or unsupported flag is supplied
- **THEN** the command displays usage, exits 2 and invokes no Docker operation

### Requirement: Resolve one consistent project identity

Each lifecycle command SHALL use `-p` or `--project-name` before exported `COMPOSE_PROJECT_NAME`, then its CLI default below. It SHALL report the selected Docker context, project, profile and layout. Implicit `.env` and unrelated Compose files SHALL NOT change the target. The CLI SHALL NOT change direct Compose file defaults or existing command behavior.

#### Scenario: Default selection from another directory
- **WHEN** no project override is supplied, even when the caller or checkout has a conflicting `.env`
- **THEN** every lifecycle command uses the following mapping from the checkout:

| Selection | CLI project |
| --- | --- |
| `ardupilot` | `sitl-copter` |
| `ardupilot --fleet` | `sitl-fleet` |
| `px4-sih` | `sitl-px4-sih` |
| `ardupilot-jsbsim` | `sitl-copter-jsbsim` |
| `ardupilot-jsbsim --split` | `sitl-ardupilot-jsbsim-split` |
| `px4-jsbsim` | `sitl-px4-jsbsim` |
| `px4-jsbsim --split` | `sitl-px4-jsbsim-split` |

#### Scenario: Project overrides
- **WHEN** the shell exports `COMPOSE_PROJECT_NAME=office` and the user specifies `-p trial`
- **THEN** the selected project is `trial`, and without the flag it is `office`; invalid names are rejected rather than silently normalized to another project

### Requirement: Keep independent automation outside CLI control

The CLI SHALL mark its own new containers, project network and named volumes at creation. Mutations SHALL require an unused target or verified matching CLI ownership, checkout, project, layout and resource roles. Unmarked, conflicting, mixed or unverifiable resources SHALL block mutation. Project names, service names, image tags or standard Compose labels alone SHALL NOT authorize adoption or cleanup.

#### Scenario: Direct Compose or automated test owns the name
- **WHEN** a direct Compose, SDK or CI deployment occupies the requested project, even with the same checkout, images and services
- **THEN** `up`, `stop` and `down` exit 1 without changing it and identify the conflict and original tooling or a distinct project as alternatives
- **AND** direct Docker, Compose and SDK use requires neither the CLI nor its metadata

#### Scenario: A retained volume conflicts
- **WHEN** no containers remain but a prospective named volume is unmarked, belongs to another layout or checkout, or is in use outside the selected deployment
- **THEN** startup refuses reuse before creating resources and does not mount, modify, relabel or delete the volume

#### Scenario: Partial or ambiguous ownership
- **WHEN** an unexpected service, duplicate, foreign network attachment, inconsistent mount or failed inspection makes the scope uncertain
- **THEN** the CLI refuses mutation, does not assume the project is absent and does not offer a force or adoption shortcut

#### Scenario: Target changes during an operation
- **WHEN** a verified container or network is replaced before a subsequent action
- **THEN** the CLI does not retarget that action by name, stops on the detected change and reports any completed steps

### Requirement: Start only prepared images and wait for readiness

`up` SHALL use the selected base configuration, exported settings and available local images without building, pulling, launching extra validators or starting unrelated services. It SHALL check applicable inputs, preserve localhost and explicit LAN publications, and wait within a bounded deadline. Success requires all selected autopilots running and healthy and any split simulator running. Only then SHALL it provide connection instructions based on observed mappings.

#### Scenario: Missing or unconfigured prerequisites
- **WHEN** SIH has no selected image, a required image or input is unavailable, or Compose cannot render or support creation without pulls, builds and recreation
- **THEN** startup exits 1 with a specific next step before creating deployment resources, without substituting a tag or creating missing bind sources

#### Scenario: Fleet or split startup
- **WHEN** all fleet vehicles are healthy or a split autopilot is healthy with its physics service running
- **THEN** the CLI reports only the selected host TCP or UDP endpoints, preserves exported address and port overrides, and distinguishes startup readiness from flight readiness

#### Scenario: Startup partially succeeds or times out
- **WHEN** a service exits, health is unavailable, a port conflicts or the wait expires
- **THEN** the CLI exits 1 without claiming readiness or reclaiming ports, reports known partial state and matching inspection commands, and leaves resources for explicit recovery

#### Scenario: Repeat startup without teardown
- **WHEN** selected project containers still exist, whether running or stopped
- **THEN** `up` does not restart, recreate or change them and directs the operator to inspect the project and explicitly use `down` before a new launch

### Requirement: Report observed service state and bounded logs

`status` and `logs` SHALL operate only on verified selected containers, including stopped ones, without launching anything. `status` SHALL show per-service state, health and actual published endpoints, distinguishing missing or unknown evidence from healthy. `logs` SHALL label each service and return a bounded snapshot, defaulting to 80 lines per service with `--tail` accepting 1 through 1000. Neither command SHALL expose another project's logs.

#### Scenario: Inspect a degraded fleet
- **WHEN** one vehicle is healthy, one has exited and the third is absent
- **THEN** status distinguishes all three and exits 1; logs can show the two available streams, identify the missing service and return an incomplete result

#### Scenario: Check split services
- **WHEN** the selected autopilot is healthy and its separate simulator is running without a Docker health check
- **THEN** status succeeds and describes the simulator as running, not independently healthy; an exited simulator prevents success

#### Scenario: Inspect existing SIH after the shell changes
- **WHEN** `PX4_SIH_IMAGE` is no longer exported or the requested port has changed since startup
- **THEN** inspection still targets the selected owned resources, shows actual rather than newly requested mappings, and needs no replacement image selection

#### Scenario: Limit output
- **WHEN** the operator requests `logs <profile> --tail 20`
- **THEN** the CLI requests at most the last 20 lines per selected service and exits after the snapshot; out-of-range values fail before Docker access

### Requirement: Stop or remove only verified deployment resources

`stop` SHALL request graceful shutdown and keep containers, network and named volumes. `down` SHALL stop remaining selected services, remove verified stopped containers and remove only the matching unused project network. Both SHALL respect dependency order and preserve all volumes, images and other deployments. Neither SHALL require the current shell to reproduce the launch environment or perform orphan removal, pruning or machine-wide changes.

#### Scenario: Stop and inspect
- **WHEN** the operator stops a split deployment
- **THEN** the vehicle is stopped before physics, the stopped containers remain available to `logs` and no storage is removed

#### Scenario: Down after a partial start
- **WHEN** only a verified subset of the requested deployment exists, with no conflicting resources
- **THEN** `down` can retire that subset without starting missing services, and a repeated `down` on the already retired selection succeeds without writes

#### Scenario: Shutdown failure
- **WHEN** a stop, removal or post-operation check fails or times out
- **THEN** the command returns 1, identifies the affected resources and incomplete work and does not escalate to a broader cleanup

### Requirement: Inventory retained storage from metadata alone

`runs` SHALL report selected project and service roles, verified named volumes, known container run roots and whether containers remain, including after `down`. It SHALL distinguish actual storage from expected but absent storage and unknown ownership. It SHALL NOT start helpers, mount volumes, read their contents, infer history or claim that retention implies resume.

#### Scenario: Retained PX4 storage
- **WHEN** `runs` inspects verified retained SIH or JSBSim storage after teardown
- **THEN** it distinguishes `/artifacts/run` within the SIH mount from `/home/px4/runs` in JSBSim and reports separate split physics storage at `/physics` only once

#### Scenario: Single and fleet inventory
- **WHEN** the single or fleet scope is selected
- **THEN** only the selected vehicle roles are reported as run locations; an unused provisioned volume is not evidence of a completed run

#### Scenario: No current resources
- **WHEN** no selected volumes or containers exist and the engine confirms absence
- **THEN** `runs` reports an empty inventory and exits 0 without creating resources, while an inaccessible or ambiguous inventory exits 1

### Requirement: Keep command outcomes predictable

Lifecycle commands SHALL exit 0 for a completed action or inventory, 1 for operational failure or an incomplete result, and 2 for usage errors. `status` SHALL exit 0 only for a ready selection. A verified already-stopped or absent selection SHALL be a no-op for `stop`; `logs` with no selected containers SHALL report absence and exit 1. No command SHALL change Docker contexts, daemon settings or WSL configuration.

#### Scenario: Engine cannot be reached
- **WHEN** the active endpoint times out or denies access
- **THEN** the CLI reports the failed stage and exits 1 without declaring an empty project, trying a different engine or recommending a disruptive reset
