# operator-discovery Specification

## Purpose

Help operators identify the available SITL profiles and check which of their selected runtime images are present on the active Docker engine before starting a deployment.

## Requirements

### Requirement: Discover the supported layouts offline

`./sitl profiles` SHALL list exactly four logical profiles with their purpose, base Compose files and service selections. Help and profile discovery SHALL work without Docker, network access, a configured image or a particular working directory.

#### Scenario: Inspect the checkout before installing Docker
- **WHEN** an operator invokes the checkout's `sitl --help` and `sitl profiles` from another directory with Python available but no Docker CLI
- **THEN** both succeed, help describes the two commands, and the listing identifies `ardupilot`, `ardupilot-jsbsim`, `px4-sih` and `px4-jsbsim`

#### Scenario: Choose the number of vehicles or physics containers
- **WHEN** the operator reads the profile listing
- **THEN** `ardupilot` distinguishes `sitl-0` alone from all three fleet services, and `px4-sih` identifies `px4`
- **AND** each experimental JSBSim profile identifies its combined default and its separate split file with an additional `physics` service, not a fifth or sixth profile

### Requirement: Discover selected service images

`./sitl images` SHALL identify the active Docker context and show each base deployment's service-to-image mapping using the checkout's base Compose files and exported environment, without implicit `.env` files. It SHALL report exact references and local image IDs when present, without claiming capability, health or qualification.

#### Scenario: Compare default and split images
- **WHEN** all images are configured and present
- **THEN** the inventory covers all six deployments, identifies the fleet services sharing an image, and distinguishes the autopilot and physics images for both split deployments
- **AND** a build-only dependency is not listed as a service of the derived deployment

#### Scenario: Respect explicit image overrides
- **WHEN** the operator exports `PX4_SIH_IMAGE=lab/sih:trial` and `PX4_JSBSIM_PHYSICS_IMAGE=lab/physics:trial` with conflicting values in a local `.env`
- **THEN** inspection uses the exported references for SIH and split PX4 physics, leaving combined PX4 and ArduPilot selections unaffected

#### Scenario: Leave PX4 SIH unconfigured
- **WHEN** `PX4_SIH_IMAGE` is unset or empty
- **THEN** the SIH row says `unconfigured`, names the variable and suggests `px4-sih:sihsim-quadx-v1.16.0` only as an example
- **AND** no reference is inspected for that row and the other deployments are still checked

### Requirement: Distinguish inventory results from inspection failures

An inventory with only `present`, `missing` or `unconfigured` outcomes SHALL exit 0. An incomplete check SHALL exit 1 with a stage-specific diagnostic, retain independent results when possible and never report an unchecked image as missing. Usage errors SHALL exit 2 before Docker access.

#### Scenario: Local image absent
- **WHEN** the engine confirms that a selected reference does not exist locally
- **THEN** the inventory marks that exact reference `missing`, continues and succeeds if all other results are known

#### Scenario: Inspection cannot be completed
- **WHEN** Docker or Compose is unavailable, rendering fails, the daemon is unreachable or image inspection is denied
- **THEN** the command exits 1, identifies the failed operation without a traceback, and distinguishes unknown results from confirmed absence

#### Scenario: Reject unsupported commands
- **WHEN** an operator invokes `./sitl up` or supplies unsupported arguments to a discovery command
- **THEN** the CLI prints usage, exits 2 and does not invoke Docker

### Requirement: Discovery is read-only

Discovery SHALL NOT build, pull, run or change images, containers, volumes, Docker settings or managed run data. It SHALL NOT install tools, contact registries to resolve images or persist a selected profile.

#### Scenario: Inspect a checkout with missing images and retained runs
- **WHEN** the operator runs both commands with a missing image and existing run data
- **THEN** no corrective action is taken, no run is started, and the checkout's configuration and retained runs are unchanged
