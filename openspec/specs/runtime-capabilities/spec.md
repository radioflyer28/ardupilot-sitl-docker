# runtime-capabilities Specification

## Purpose

Give operators actionable configuration errors when a selected deployment needs components the runtime does not include.

## Requirements

### Requirement: Report unavailable dynamics before launch

Managed validation, configuration previews where supported, and startup SHALL reject an unavailable backend or deployment before preparing storage or starting processes. Errors SHALL identify the selection and a corrective action without a traceback or silent fallback.

#### Scenario: Base ArduPilot lacks the local adapter
- **WHEN** local JSBSim is selected without the packaged local adapter
- **THEN** the command exits nonzero, identifies missing local JSBSim support, recommends the combined image and leaves the run root untouched

#### Scenario: Base PX4 lacks integration support
- **WHEN** JSBSim is selected on an SIH image without the PX4 integration helpers
- **THEN** the error identifies the required PX4 JSBSim deployment rather than exposing a Python import error

#### Scenario: Unknown backend
- **WHEN** the requested backend name is unknown
- **THEN** the diagnostic identifies the invalid value or accepted choices rather than suggesting installation of JSBSim

### Requirement: Check only components required by the selected deployment

Internal dynamics SHALL NOT require optional physics components. External operation SHALL NOT require a local physics interpreter when the necessary external integration is available.

#### Scenario: External ArduPilot without local physics
- **WHEN** a valid external ArduCopter configuration uses an independent simulator and no local adapter is installed
- **THEN** preflight does not reject it for missing local physics support

#### Scenario: Combined deployment with a missing interpreter
- **WHEN** integration helpers are present but the selected local interpreter is unavailable
- **THEN** the error identifies the interpreter problem rather than claiming the backend is unknown
