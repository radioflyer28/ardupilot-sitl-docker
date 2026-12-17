# Proposal

## Why

M2 operator experience (audit §§5.2 and 7, building on F05 and F06): at `d8dc6bc` operators must match four logical profiles to six Compose files and determine which images they already have. The existing base check answers a build question, not which runtime images a deployment selects.

## What Changes

- Introduce a repository-local `./sitl` with two read-only commands and built-in help.
- `./sitl profiles` lists the four profiles offline, distinguishing single Copter from the fleet and combined JSBSim from the optional split deployments.
- `./sitl images` reports runtime image references by deployment and service, checks the active Docker engine for local IDs, and distinguishes missing images, unconfigured selections and failed checks.
- Leave PX4 SIH unconfigured without a nonempty `PX4_SIH_IMAGE`. Suggest the README example without selecting or inspecting it on behalf of SIH. Continue with other deployments.

## Capabilities

### New Capabilities

- `operator-discovery`: discover supported profile layouts and inspect their selected runtime images without running them.

### Modified Capabilities

None. The CLI consumes existing Compose, storage and image selection contracts. Local availability does not establish runtime capability, health or qualification.

## Impact

A host-side Python 3 command for Linux and WSL, host tests and concise documentation. Covers `ardupilot`, `ardupilot-jsbsim`, `px4-sih` and `px4-jsbsim`. No installation, service, new Python packages or changes to existing commands, images, deployment defaults, network settings or retained data.

Diagnostics, build dependencies, configuration validation, lifecycle commands, live capability probes and broader WSL guidance are separate follow-ups. No firmware builds, pulls or live containers are needed for this proposal.
