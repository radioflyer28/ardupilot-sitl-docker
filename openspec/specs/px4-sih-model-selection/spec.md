# px4-sih-model-selection Specification

## Purpose

Let operators rely on the model selected for a PX4 SIH image while allowing a different model to be requested at launch.

## Requirements

### Requirement: SIH release images retain the selected default

For each model accepted by the two-argument SIH release command, the resulting image SHALL default to the requested model without requiring a runtime override. The command SHALL preserve its model-specific tag and archive naming conventions.

#### Scenario: Build a non-default image
- **WHEN** the operator builds `sihsim_airplane v1.16.0` with the default repository and archive output
- **THEN** the image tag is `px4-sih:sihsim-airplane-v1.16.0` and the archive name is `px4-sih-sihsim-airplane-v1.16.0.docker.tar.zst`
- **AND** the image supplies `PX4_SIM_MODEL=sihsim_airplane` by default

#### Scenario: Build without specifying a model
- **WHEN** the SIH Dockerfile is built directly without the optional model build argument
- **THEN** the image defaults to `sihsim_quadx`

#### Scenario: Reject an unknown release model
- **WHEN** the two-argument release command receives an unsupported model
- **THEN** it reports the unsupported model and exits with status 2 before invoking Docker

### Requirement: Runtime overrides take precedence

For SIH, a nonempty `MODEL` SHALL take precedence over the container's `PX4_SIM_MODEL`, which can come from the image or a direct runtime override. When neither has a nonempty value, the selected model SHALL be `sihsim_quadx`.

#### Scenario: Use an image default directly
- **WHEN** a rebuilt airplane image runs with no runtime model overrides
- **THEN** the PX4 process receives `PX4_SIM_MODEL=sihsim_airplane`

#### Scenario: Override the image environment directly
- **WHEN** a direct run supplies `PX4_SIM_MODEL=sihsim_hexa` and an empty `MODEL`
- **THEN** the PX4 process receives `PX4_SIM_MODEL=sihsim_hexa`

#### Scenario: Resolve competing selections
- **WHEN** the container receives `MODEL=sihsim_quadx` and `PX4_SIM_MODEL=sihsim_airplane`
- **THEN** the PX4 process receives `PX4_SIM_MODEL=sihsim_quadx`

#### Scenario: Fall back without a usable default
- **WHEN** both model variables are empty or absent in the container
- **THEN** the PX4 process receives `PX4_SIM_MODEL=sihsim_quadx`

### Requirement: SIH Compose respects the image selection

The SIH Compose deployment SHALL defer to the image's native model default when `MODEL` is unset or empty and SHALL forward a nonempty `MODEL`. It SHALL NOT derive the model from the image tag or implicitly forward the host's `PX4_SIM_MODEL`.

#### Scenario: Defer to a rebuilt image
- **WHEN** the operator selects a rebuilt airplane image through `PX4_SIH_IMAGE` with `MODEL` unset or empty, even if the shell exports `PX4_SIM_MODEL=sihsim_hexa`
- **THEN** Compose supplies no nonempty model override and the SIH launch selects `sihsim_airplane`

#### Scenario: Use an older image with an explicit override
- **WHEN** the selected image still defaults to quad-X and the operator supplies `MODEL=sihsim_airplane` to Compose
- **THEN** the SIH launch selects `sihsim_airplane` regardless of the tag
