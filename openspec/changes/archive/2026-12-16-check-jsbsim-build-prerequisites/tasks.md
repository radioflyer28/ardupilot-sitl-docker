# Tasks

## 1. Add a read-only build check

- [x] 1.1 Capture the missing-base case with a fake Docker CLI. Assert nonzero status and no build, pull, login, bootstrap or settings mutations; verify the exact profile/reference and recovery guidance.
- [x] 1.2 Implement the helper and host tests for both profiles, missing tools, unknown arguments, unreachable server, multiple node sections, unsupported driver, context mismatch, permissions, absent and present exact tags. Check call logs and exit codes, not only messages.
- [x] 1.3 Update README, both JSBSim guides, changelog and scripts DOX. Verify each combined and split autopilot example passes the same reference to preflight and Buildx, and simulated failure stops the chain. Keep simulator-only examples independent.
- [x] 1.4 Run shell syntax and host CI checks. Record any read-only real-engine inspection separately from opt-in builds; never invoke a build to reproduce the registry error without approval.

## Verification evidence

- The recording Docker fake verified exact references, diagnostics, read-only calls and the failure gates in all six documented build chains. Read-only inspection on the default context and default docker-driver builder found `ardupilot-sitl:copter-4.6.3` (`sha256:f8d9086f1b68625ea42c8e04a13e21ff0872a4be630094611791919de925818f`) and reported `px4-sih:sihsim-quadx-v1.16.0` missing. This checks local availability, not compatibility or a successful build.
- Integrated host checks passed: 90 tests, syntax, LF, JSON and Compose configuration for localhost and LAN. No base resolution, image builds, installed-image execution or live simulations were performed.
