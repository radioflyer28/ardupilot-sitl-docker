# Tasks

## 1. Select a built vehicle by default

- [x] 1.1 Reproduce the Plane mismatch with a mocked release build and a Plane-only fixture. Add failing packaging and managed preview tests that distinguish the actual built target from the current hard-coded Copter/quad environment.
- [x] 1.2 Carry the selected target list from builder to runtime. Verify packaging for all four `WAF_TARGET` values, a singleton `WAF_ALL_TARGETS`, the default list and unchanged release tags. Keep the record outside upstream sources and out of user storage.
- [x] 1.3 Apply defaults at the resolver boundary. Verify all four fixture binaries, release-specific default frames, CLI/environment precedence, absent legacy metadata, explicit mismatched selection, missing executables and unchanged multi-target, fleet and JSBSim behavior.
- [x] 1.4 Update README, `env.list` guidance, design, changelog and affected DOX. Confirm the commands distinguish omitted from explicit Copter settings and show a valid fallback for older images.

## 2. Check integrated defaults

- [x] 2.1 Run host regression, Compose, syntax and whitespace checks. Record fixtures separately from opt-in Dockerfile resolution, builds and installed-entrypoint checks. If authorized, use isolated tags and compare validation and preview to actual packaged metadata and executables for each tested release.

## Verification evidence

- Plane, Rover and Sub fixtures initially selected an unavailable Copter binary. Four mocked release invocations retained their tags and target arguments. Fake Waf verified the builder record for all four targets, a singleton list and the standard list. All four managed fixture validations passed, including a separate Plane CLI override of `env.list`; three rendered fleet services retained Copter/quad. These are not firmware build results.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
