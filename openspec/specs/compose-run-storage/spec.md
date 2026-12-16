# compose-run-storage Specification

## Purpose

Keep retained vehicle and physics data separate when operators switch Compose deployments, while preserving explicit access to previous projects.

## Requirements

### Requirement: Each deployment has a stable default project

Without a project override, each base deployment SHALL use a stable project name independent of the checkout directory and SHALL share no named run volume with another base deployment.

#### Scenario: Select a default project from any checkout
- **WHEN** an operator renders a base file without a project override
- **THEN** the project name matches this mapping:

| Base file | Default project |
| --- | --- |
| `compose.sitl.yml` | `sitl-ardupilot` |
| `compose.jsbsim.yml` | `sitl-ardupilot-jsbsim` |
| `compose.jsbsim-split.yml` | `sitl-ardupilot-jsbsim-split` |
| `compose.px4-sih.yml` | `sitl-px4-sih` |
| `compose.px4-jsbsim.yml` | `sitl-px4-jsbsim` |
| `compose.px4-jsbsim-split.yml` | `sitl-px4-jsbsim-split` |

#### Scenario: Switch from SIH to JSBSim
- **WHEN** an operator stops default SIH without removing its volumes and selects either default PX4 JSBSim deployment
- **THEN** JSBSim uses a different vehicle volume and leaves the SIH data untouched

#### Scenario: Compare all default deployments
- **WHEN** the six base configurations are rendered without project overrides
- **THEN** they select the six listed projects and ten distinct named run volumes, including three separate internal ArduPilot vehicle volumes and one physics volume per split deployment
- **AND** each split vehicle reads its own simulator's physics volume read-only

#### Scenario: Return to a deployment
- **WHEN** an operator selects the same default deployment again after an ordinary `down`
- **THEN** it selects the same retained volume names without requiring a reset or migration

### Requirement: Overlays retain the base project's storage

A supported model or qualification overlay SHALL preserve its base deployment's project and named run volumes.

#### Scenario: Add an overlay
- **WHEN** a JSBSim base is paired with its matching model overlay or the internal ArduPilot base with its qualification overlay
- **THEN** the resolved project and named run volumes match the base alone for the same project selection

### Requirement: Operators can select existing projects

Compose SHALL honor `-p` over `COMPOSE_PROJECT_NAME` and either over the deployment default. Explicit selection SHALL preserve the existing project-prefixed volume names and mount locations for that deployment.

#### Scenario: Select a matching legacy project
- **WHEN** an operator selects the former project `lab` with `-p lab` for SIH while `COMPOSE_PROJECT_NAME` is set to `other`
- **THEN** the project is `lab` and `lab_px4-runs` mounts at `/artifacts` with the run root at `/artifacts/run`

#### Scenario: Select a separate checkout's project
- **WHEN** an operator sets `COMPOSE_PROJECT_NAME=lab2` without `-p` for split PX4 JSBSim
- **THEN** the deployment uses `lab2_px4-runs` and `lab2_physics-runs` rather than its default volumes

### Requirement: Retained data is not automatically converted

Changing defaults SHALL NOT migrate, delete or claim incompatible data. The operator instructions SHALL describe how to identify and stop the previous project, reuse matching storage and roll back without deleting volumes.

#### Scenario: Explicit override recreates a layout conflict
- **WHEN** an operator explicitly directs JSBSim to a volume containing only an SIH-managed subdirectory and no ownership marker at the volume root
- **THEN** startup refuses the unowned nonempty root and preserves the SIH data
