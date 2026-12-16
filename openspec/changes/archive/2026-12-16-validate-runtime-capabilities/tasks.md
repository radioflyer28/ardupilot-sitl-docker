# Tasks

## 1. Diagnose unsupported selections

- [x] 1.1 Create host fixtures matching base and derived helper layouts, excluding checkout-only imports. Reproduce the ArduPilot traceback and PX4 module diagnostic through their managed interfaces; assert failures precede writes or subprocess startup.
- [x] 1.2 Add the required-component checks and errors. Cover unknown values, missing helpers, missing interpreter, internal mode, external ArduPilot without a local adapter, both derived deployments and a broken installed dependency. Verify exit codes, messages and no silent fallback.
- [x] 1.3 Check `COPY` sources, build context and mounted qualification paths for any shared helper. Update troubleshooting, design, changelog and DOX. Run host tests and Compose checks; record separately any approved installed-image checks against actual entrypoints.

## Verification evidence

- Reduced helper layouts derived from all four Dockerfiles reproduced the ArduPilot traceback and PX4 module diagnostic before the fix. Afterward, 44 focused tests passed, including invalid selections, missing components, a broken dependency, internal dynamics and external operation without a local interpreter. Checked packaging and qualification helper paths; fixtures do not exercise installed entrypoints.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
