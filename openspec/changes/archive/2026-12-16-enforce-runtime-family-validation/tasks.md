# Tasks

## 1. Require the managed family

- [x] 1.1 Add a failing ArduPilot supervisor regression in `docker/test_runtime.py`: a matching-ID PX4-only stream must never produce readiness, must time out and must leave no owned child running.
- [x] 1.2 Pass the ArduPilot family in the actual initializer command. Verify no-plan, selected-plan and overridden-master paths, including no transfer on a mismatch and success after a correct heartbeat. Retain PX4 and standalone helper tests.
- [x] 1.3 Update readiness wording in `docs/DESIGN.md`, changelog and Docker DOX. Run host tests and syntax checks, verify timeouts and cleanup, and record that installed-image checks are separate opt-in evidence.

## Verification evidence

- The original managed command accepted a matching-ID PX4 heartbeat. After the fix, fake processes showed no readiness on a wrong-family-only stream, failed status at timeout and child cleanup. The overridden endpoint and selected mission succeeded only after an initialized ArduPilot heartbeat and acknowledgement. PX4 and standalone uploader regressions passed; dry runs parsed 5 mission, 4 fence and 1 rally items.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
