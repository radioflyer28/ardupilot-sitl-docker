# local-build-preflight Specification

## Purpose

Tell operators whether the local prerequisites for a derived JSBSim autopilot build are available before invoking Buildx.

## Requirements

### Requirement: Check the exact local base in the active build environment

The preflight SHALL succeed only for a supported profile, reachable Docker server, usable local-store builder and successful inspection of the supplied base reference. It SHALL report the profile, reference, context, builder and image ID on success without starting a build or changing Docker state.

#### Scenario: Different base than the Dockerfile default
- **WHEN** a PX4 build explicitly selects an available release image instead of the historical qualification tag
- **THEN** the check inspects that release reference and reports its local ID without requiring the historical tag

#### Scenario: Local image missing
- **WHEN** the engine reports the exact selected base does not exist
- **THEN** the command exits nonzero, identifies the profile, reference and active environment, suggests building locally or loading an archive, and the documented build chain stops before Buildx build

### Requirement: Distinguish environment failures from missing images

The helper SHALL fail with a stage-specific diagnostic when tooling, server access, builder visibility or inspection fails for reasons other than a missing image. It SHALL NOT suggest registry credentials as the default remedy.

#### Scenario: Client available but server unreachable
- **WHEN** Docker reports a client but cannot contact the selected daemon
- **THEN** the check reports a connection problem and does not claim the image is missing

#### Scenario: Separate builder store
- **WHEN** the selected builder cannot be verified to use the active local engine's image store
- **THEN** the check explains the unsupported selection and fails without switching or bootstrapping builders
