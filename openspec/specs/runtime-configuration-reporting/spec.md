# runtime-configuration-reporting Specification

## Purpose

Make differences between JSBSim configuration previews and launch records explicit without requiring a running simulator for preflight.

## Requirements

### Requirement: Preview distinguishes generated and deferred values

ArduPilot `--print-effective-config` and PX4 `--validate` for JSBSim SHALL identify the preview phase, generated settings and values awaiting startup. They SHALL retain existing fields and types and SHALL NOT prepare storage, resolve a simulator peer over the network or start processes.

#### Scenario: Preview the final ArduPilot layer
- **WHEN** a user previews JSBSim with user-supplied parameter files and a simulator hostname
- **THEN** the existing input list remains ordered, the mandatory final layer and its known values are described separately, and address resolution is identified as pending

#### Scenario: Preview before PX4 physics exists
- **WHEN** PX4 JSBSim validation runs without a connected simulator
- **THEN** it reports that physics instance identity and model-derived parameters await startup without fabricating values or requiring a live peer

### Requirement: Launch records describe the actual inputs

The existing JSBSim `effective-config.json` SHALL identify the launch phase and show the actual resolved settings used for launch. Values already resolved SHALL NOT remain marked as deferred.

#### Scenario: ArduPilot launch
- **WHEN** the supervisor stages parameters and prepares the vehicle command
- **THEN** the recorded model matches the resolved launch address and the final generated file appears once, last in the recorded and launched parameter order, with the settings described at preview

#### Scenario: PX4 launch
- **WHEN** valid simulator geometry and instance identity become available
- **THEN** the launch report identifies that instance and contains the same generated parameter values supplied to PX4
