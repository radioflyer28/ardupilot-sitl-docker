# operator-image-preparation Specification

## Purpose

Let operators prepare the documented local images for a selected SITL deployment and check installed autopilot configuration without starting a simulation or touching retained runs.

## Requirements

### Requirement: Select one supported deployment

`./sitl build <profile>` and `./sitl validate <profile>` SHALL use the four discovery profiles from any working directory. Both accept `--split` only for JSBSim. Only validation accepts `--fleet`, only for `ardupilot`. Only build accepts `--rebuild` and, for JSBSim only, `--with-base`. Help SHALL work offline. Invalid usage SHALL exit 2 before Docker access or filesystem changes.

#### Scenario: Default scope
- **WHEN** the operator selects `ardupilot` or a JSBSim profile without layout flags
- **THEN** the CLI selects the shared Copter image for build and `sitl-0` for internal validation, or the single combined JSBSim service for either command

#### Scenario: Invalid selection or offline help
- **WHEN** the operator requests help without Docker or supplies a missing or unknown profile, incompatible flags or an unsupported option
- **THEN** help succeeds, invalid invocations show usage and exit 2, and neither invokes Docker

### Requirement: Build only the documented local outputs

Build SHALL target the documented Copter 4.6.3 and PX4 `sihsim_quadx` v1.16.0 releases and their base Compose JSBSim tags. It SHALL load locally, never publish or archive, and never write to custom tags. Conflicting selected image overrides SHALL stop the operation before building. Direct release and Docker commands SHALL remain available for custom workflows.

#### Scenario: Base releases
- **WHEN** the required output is missing and the operator runs `build ardupilot` or `build px4-sih`
- **THEN** the corresponding local release is `ardupilot-sitl:copter-4.6.3` or `px4-sih:sihsim-quadx-v1.16.0`, even when the SIH runtime selection is unset
- **AND** the CLI does not persist that selection or require host archive tools

#### Scenario: Combined and split outputs
- **WHEN** either JSBSim layout is built from scratch with its base available
- **THEN** the default produces the combined image only and `--split` produces the separate autopilot and simulator images matching that profile's documented split services

#### Scenario: Ambient build settings
- **WHEN** the shell requests registry or archive output, a custom release repository or a different build recipe
- **THEN** the CLI prevents those settings from redirecting the documented build and never pushes or exports an archive

#### Scenario: Custom deployment selection
- **WHEN** an exported image override would select a different final tag for this build
- **THEN** the CLI identifies the mismatch and directs the operator to the documented settings or manual commands without building or retagging

### Requirement: Protect existing images and verify results

Build SHALL inspect all selected output tags before starting work. It SHALL reuse present outputs without asserting freshness unless `--rebuild` explicitly requests replacement. Unknown inspection results SHALL block writes. Success SHALL require verified local IDs for all selected outputs and report what was reused or built, the active context and a matching validation command.

#### Scenario: Already available
- **WHEN** all selected outputs exist and `--rebuild` is absent
- **THEN** build succeeds without running any build, requiring a build-only base or starting a validator, and reports the reused IDs
- **AND** for SIH it prints `export PX4_SIH_IMAGE=px4-sih:sihsim-quadx-v1.16.0` before the suggested validation command

#### Scenario: Partial split installation
- **WHEN** the split autopilot exists but the simulator is missing and `--rebuild` is absent
- **THEN** only the simulator is built, without requiring or building a firmware base

#### Scenario: Explicit rebuild
- **WHEN** both split outputs exist and the operator requests `--split --rebuild --with-base` with the firmware base present
- **THEN** both final outputs are rebuilt, the existing firmware base is not rebuilt and the final IDs come from fresh inspections

#### Scenario: Uncertain output or failed build
- **WHEN** inspection is inconclusive, a build fails or its reported output cannot be verified locally
- **THEN** the command exits 1, identifies the stage and affected reference, stops dependent work and leaves previously completed outputs in place without claiming overall success

### Requirement: Gate derived autopilot builds on a verified base

Before a combined or split autopilot build the CLI SHALL require a reachable Linux engine, a builder verified to use its local store and the exact corresponding release base. Only confirmed absence plus `--with-base` permits building that prerequisite. It SHALL verify the resulting base before use, never substitute a different tag and never attempt a registry pull to repair a missing local firmware base.

#### Scenario: Missing firmware without permission
- **WHEN** a derived autopilot must be built and its base is absent without `--with-base`
- **THEN** the CLI exits 1 before any build, names the missing tag, gives the corresponding base build command and explains the opt-in alternative

#### Scenario: Missing firmware with permission
- **WHEN** `build px4-jsbsim --with-base` needs a missing release base and the build environment is suitable
- **THEN** it builds the documented SIH release once, verifies it in the selected store and explicitly uses that tag instead of the Dockerfile's historical base
- **AND** the equivalent ArduCopter operation uses the documented Copter release

#### Scenario: Environment or prerequisite failure
- **WHEN** the engine is unavailable, the selected builder cannot see local bases, base inspection is denied or prerequisite creation or verification fails
- **THEN** the command identifies the failing stage, does not treat unknown as missing, and never starts the derived build or changes the context or builder

### Requirement: Validate the selected installed autopilots

Validation SHALL use the selected base Compose render with exported variables, no implicit `.env`, and the same services as targeted doctor. It SHALL require all selected local runtime images and applicable inputs before running each selected autopilot's installed `--validate` with its rendered settings. It SHALL report results per service and distinguish configuration checks from runtime health, physics behavior and flight qualification.

#### Scenario: Fleet configuration
- **WHEN** `validate ardupilot --fleet` succeeds
- **THEN** all three services are checked independently with their merged `env.list`, instance and SYSID values, even though they share an image

#### Scenario: SIH image and model selection
- **WHEN** `PX4_SIH_IMAGE` is unset or empty during `validate px4-sih`
- **THEN** validation fails with selection guidance before running a container, even if the example tag exists locally
- **AND** when explicitly selected, the image receives any rendered `MODEL` override or retains the installed default for an empty override

#### Scenario: Split physics is present but not validated
- **WHEN** the selected JSBSim deployment is split
- **THEN** the autopilot receives the external deployment settings and the report identifies the simulator image as checked for presence only, without executing it or requiring the firmware build base

#### Scenario: Invalid configuration
- **WHEN** a selected image is missing or unknown, rendering fails, a required input is unavailable or an installed validator rejects the configuration
- **THEN** validation exits 1, identifies the selection and failure stage, preserves useful validator diagnostics and never falls back to a different image or host implementation

### Requirement: Isolate validation from running deployments

Validation SHALL use disposable containers with networking and health checks disabled, no pulls, no port publication and no run or physics volume mounts. Only required read-only input binds are permitted. It SHALL NOT build, start a vehicle or simulator, modify managed storage, or disturb existing workloads. Failures, timeouts and cleanup problems SHALL be reported without unrelated cleanup.

#### Scenario: Read-only PX4 inputs
- **WHEN** a selected PX4 service has a configuration directory and selected plans
- **THEN** the installed validator receives the existing directory read-only at `/configs` without creating missing sources or attaching the service's retained storage

#### Scenario: Existing simulation or interrupted validation
- **WHEN** a project is already using the selected layout's ports and volumes and validation completes, times out or is interrupted
- **THEN** validation uses neither those ports nor those volumes and only its own temporary resources are eligible for cleanup
- **AND** a failed check or unconfirmed cleanup cannot produce a successful report

### Requirement: Keep operations explicit and outcomes predictable

Both commands SHALL exit 0 only for complete success, 1 for operational failure and 2 for usage errors. They SHALL NOT change Docker or WSL settings, restart services, prune resources or persist deployment choices. Existing `profiles`, `images`, `doctor` and standalone preflight commands SHALL retain their behavior.

#### Scenario: Independent operations
- **WHEN** an operator inventories, diagnoses, builds or validates a deployment
- **THEN** inventory and diagnostics remain observational, build does not invoke validation containers, and validation never triggers a build or starts a Compose project
