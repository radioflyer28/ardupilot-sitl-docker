# ardupilot-image-defaults Specification

## Purpose

Ensure an unconfigured managed ArduPilot launch selects a vehicle actually built into its single-target image.

## Requirements

### Requirement: Default to the single built target

Without vehicle or frame overrides, a single-target ArduPilot image SHALL select the built vehicle and its packaged default frame for validation, preview and managed launch. No runtime compilation or substitution of another vehicle is permitted.

#### Scenario: Resolve single-target images
- **WHEN** the only built target is `copter`, `plane`, `rover` or `sub`
- **THEN** the resolved vehicle is respectively `ArduCopter`, `ArduPlane`, `Rover` or `ArduSub` and the selected default frame references its installed executable

#### Scenario: Missing packaged executable
- **WHEN** the selected frame's executable is missing or not executable
- **THEN** preflight fails before claiming storage or launching rather than switching targets

### Requirement: Preserve deliberate operator selection

CLI options SHALL retain precedence over explicit environment values, and explicit values SHALL override image-derived defaults. Standard multi-target images SHALL retain Copter/quad as the default.

#### Scenario: Override frame in a single-target image
- **WHEN** a valid frame is selected on the command line and a different frame is supplied by the environment
- **THEN** preview and launch use the CLI frame subject to the existing metadata and binary checks

#### Scenario: Explicit Copter configuration on a Plane-only image
- **WHEN** an operator selects Copter/quad via `env.list` on a Plane-only image without a CLI override
- **THEN** validation reports the unavailable Copter binary rather than silently changing the requested vehicle

#### Scenario: Standard multi-target image
- **WHEN** all four standard binaries are built and no vehicle or frame is specified
- **THEN** the managed runtime selects ArduCopter and quad
