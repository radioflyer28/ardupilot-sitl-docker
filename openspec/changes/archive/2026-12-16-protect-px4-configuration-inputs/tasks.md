# Tasks

## 1. Validate before claiming storage

- [x] 1.1 Add failing PX4 validation and fake-launch tests for equal and nested roots, absolute and relative plan paths, and symlinks into a marked run. Verify all three plan types, refusal without children, unchanged sentinel content and absence of new locks, status or history.
- [x] 1.2 Share resolved-path validation between `docker/sitl_config.py` and `docker/px4_supervisor.py`. Verify valid siblings, source aliases, fresh and supported resume paths, unchanged health behavior and ArduPilot regression coverage.
- [x] 1.3 Check combined and split JSBSim status/catalog boundaries and packaging in both families. Update PX4 input guidance, Docker DOX and changelog; verify host tests, syntax and documented paths. Record installed-image checks separately if authorized.

## Verification evidence

- Eight previously accepted layouts now fail before startup. Host fixtures exercised equal and nested roots and absolute, relative and symlinked plans across fresh and resume. Marked storage retained its contents. Valid siblings, ArduPilot input checks, JSBSim catalog/status restrictions and health tests passed.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
