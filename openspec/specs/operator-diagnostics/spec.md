# operator-diagnostics Specification

## Purpose

Let operators diagnose Docker and SITL prerequisites on Linux or WSL without changing the host, disturbing existing simulations or mistaking an advisory for a launch requirement.

## Requirements

### Requirement: Report the active Docker environment

`./sitl doctor` with or without a profile SHALL distinguish the host platform, Docker CLI, active context, client and server, Linux engine and Compose support for `up --wait`. Failed checks SHALL identify the affected stage and a non-disruptive next step. Independent checks SHALL continue where possible, with blocked checks clearly skipped and no traceback.

#### Scenario: Docker CLI is unavailable
- **WHEN** Docker cannot be found on the host
- **THEN** doctor identifies the missing client, reports independent host checks and does not claim the engine refused a connection or any image is missing

#### Scenario: Client only in WSL
- **WHEN** a WSL shell has the Docker CLI but cannot reach the selected local engine
- **THEN** doctor distinguishes client availability from server failure and suggests checking Docker Desktop status, the selected context and integration for the current distribution without asserting an unverified root cause

#### Scenario: Context and endpoint differ from common defaults
- **WHEN** a non-default context or an endpoint override selects a reachable Linux engine
- **THEN** doctor reports the selection and does not require `/var/run/docker.sock` or assume the default context is correct

#### Scenario: Unsupported runtime environment
- **WHEN** the selected context cannot be resolved, the engine is not Linux, or Compose is absent or lacks `up --wait`
- **THEN** doctor reports the specific failed requirement rather than a missing image or a generic installation error

### Requirement: Separate general advisories from runtime requirements

General diagnostics SHALL summarize local runtime image availability across the discovery catalog. Both modes SHALL distinguish optional host clients, build tooling, builder compatibility with local bases, archive support and host storage from prerequisites for running prebuilt images. Warnings alone SHALL NOT prevent success.

#### Scenario: Partial installation
- **WHEN** Docker and Compose meet runtime requirements but some images are missing or SIH is unconfigured
- **THEN** general doctor reports the gaps, distinguishes unconfigured from missing and exits 0 without selecting the suggested SIH example

#### Scenario: Build or client tools unavailable
- **WHEN** Buildx is unavailable, the builder cannot be verified to share the local store, or `zstd` or `mavproxy.py` is absent
- **THEN** doctor explains which build, archive or optional client operation is affected without declaring an otherwise usable prebuilt deployment unusable

#### Scenario: Host storage concerns
- **WHEN** a cache, export or artifact destination is inaccessible, unwritable or on a filesystem with no available space
- **THEN** doctor identifies the affected path and warns without creating files or claiming to measure Docker Desktop's internal disk capacity

### Requirement: Scope required checks to one deployment

`./sitl doctor <profile>` SHALL use the discovery catalog and exported-variable Compose rules. It SHALL require a valid selection, a successful base render, local presence of the selected services' runtime images and readable required host inputs. It SHALL NOT require images for other layouts or build-only bases, nor certify firmware compatibility or readiness.

#### Scenario: Single vehicle versus fleet
- **WHEN** `doctor ardupilot` is compared with `doctor ardupilot --fleet`
- **THEN** the first selects `sitl-0` only and the second selects `sitl-0`, `sitl-1` and `sitl-2`, reporting the effective project and selected services

#### Scenario: Combined versus split physics
- **WHEN** either JSBSim profile has its combined image installed but lacks its split physics image
- **THEN** the default checks only the combined service while `--split` checks both services and fails for the missing physics image

#### Scenario: Missing or inaccessible image selection
- **WHEN** `doctor px4-sih` has no nonempty `PX4_SIH_IMAGE`, or a selected reference is absent or cannot be inspected
- **THEN** doctor fails, differentiates unconfigured, missing and unknown, and offers a relevant next step without falling back to another image

#### Scenario: Missing configuration input
- **WHEN** a selected local deployment requires an unreadable bind source or a selected PX4 plan is absent under its mapped configuration directory
- **THEN** doctor identifies the affected service and input and fails before any run or volume operation

### Requirement: Assess published endpoints passively

Targeted diagnostics SHALL display the selected services' rendered host addresses, ports and protocols, including explicit LAN bindings. They SHALL use only passive evidence for potential conflicts, warn on overlap or incomplete visibility and never guarantee that a future port publication will succeed.

#### Scenario: Existing publication overlaps a requested endpoint
- **WHEN** a running container publishes a matching TCP port on all IPv4 interfaces and the selected service requests that port on localhost
- **THEN** doctor warns of the possible overlap without treating a UDP-only publication as the same conflict or attempting to reclaim the port

#### Scenario: Partial visibility
- **WHEN** Windows, a remote context or unavailable local socket information prevents complete host inspection
- **THEN** doctor labels the limitation, does not treat unrelated workstation sockets as remote evidence, and does not fail solely for uncertain port availability

### Requirement: Preserve shared workstation state

Doctor SHALL be observational only, including on error, and SHALL NOT restart Docker Desktop, Docker daemons or WSL, change contexts or settings, bootstrap builders, install packages, build or pull images, alter containers or volumes, bind ports or send traffic to published services. It SHALL NOT recommend a disruptive reset as a diagnostic step.

#### Scenario: Another operator is running a long test
- **WHEN** a conflicting publication, builder error or unreachable daemon is encountered during diagnostics
- **THEN** the report offers inspection steps only and leaves existing workloads, Docker configuration and retained data untouched

### Requirement: Provide predictable outcomes

Doctor SHALL summarize required failures and warnings. Exit 0 means all required checks passed, exit 1 means at least one required check failed or could not be verified, and exit 2 means invalid usage. Help SHALL succeed offline. Existing `profiles` and `images` outcomes SHALL remain unchanged.

#### Scenario: Invalid deployment combination
- **WHEN** a profile is unknown, a layout flag is supplied without a profile, both flags are combined, `--fleet` is used outside `ardupilot` or `--split` is used outside JSBSim
- **THEN** usage is shown and doctor exits 2 before Docker access

#### Scenario: Required check times out
- **WHEN** a required check exceeds its time limit
- **THEN** doctor returns 1 with a bounded diagnostic identifying the incomplete stage rather than hanging or returning a successful result
