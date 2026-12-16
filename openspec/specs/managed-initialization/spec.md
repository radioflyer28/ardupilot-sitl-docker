# managed-initialization Specification

## Purpose

Prevent managed simulations from reporting successful initialization against an unintended autopilot family.

## Requirements

### Requirement: Managed initialization requires a matching family

Each managed runtime SHALL require an initialized heartbeat from its own autopilot family, selected system ID and component 1 before starting plan transfer or reporting readiness. Changing the endpoint SHALL NOT change this identity.

#### Scenario: Wrong family without plans
- **WHEN** only PX4 heartbeats match the ArduPilot system and component through the initialization deadline
- **THEN** the run fails without becoming ready and shuts down its owned processes

#### Scenario: Correct family arrives after a mismatch
- **WHEN** an overridden ArduPilot endpoint sends a matching-ID PX4 heartbeat followed by an initialized matching ArduPilot heartbeat before the deadline
- **THEN** transfer can begin only after the second heartbeat and readiness still requires acceptance of all selected plans

#### Scenario: PX4 remains family-specific
- **WHEN** a managed PX4 run receives only ArduPilot heartbeats with the expected IDs
- **THEN** initialization times out without uploading plans or reporting readiness
