# Tasks

## 1. Explain generated ArduPilot settings

- [x] 1.1 Add failing host previews for local and external JSBSim, with and without user layers. Verify ordered inputs, final-layer disclosure, pending address and absence of run files, DNS lookups or children.
- [x] 1.2 Share the existing generated settings between reporting and staging. Compare preview values to staged content, launch arguments and persisted JSON under mocked startup. Verify `resolve-sitl-config.py`, ordinary internal output and existing CLI flags remain compatible. Update README and ArduCopter guidance.

## 2. Explain deferred PX4 settings

- [x] 2.1 Add validation and simulated handshake tests in the PX4 host suite. Verify preview requires no live physics and launch JSON agrees with the generated parameter script and actual instance in local and external modes.
- [x] 2.2 Implement the additive report in the supervisor and physics helper. Verify no change to startup or SIH outputs. Update PX4 guidance, design, changelog and DOX with examples of both phases and legacy records.

## 3. Confirm compatibility

- [x] 3.1 Run host regression, Compose and syntax checks. Compare existing JSON keys and types and check links. Keep any authorized installed-image evidence distinct from mock launch results.

## Verification evidence

- All six preview cases initially lacked `resolution`. Local and external ArduPilot tests with and without a user layer compared the ordered launch arguments, staged file and persisted JSON. Both PX4 modes matched the simulated peer identity and generated parameter script. Existing field expressions were retained; internal dynamics do not add the report.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
