# Tasks

## 1. Explicit targets and ownership

- [x] 1.1 Add executable-level lifecycle tests in `scripts/` using disposable checkouts, isolated PATH, a stateful recording Docker fake with an argument allowlist, and unrelated-workload and retained-data sentinels. Capture the initial missing-command failures and verify that the harness cannot reach a real engine.
- [x] 1.2 Add help, parsing and shared target selection for the six commands. Verify all seven selections, override precedence, conflicting `.env`, alternate working directories, repeated selection, invalid names, incompatible flags and exit 2 without Docker. Document project choices and direct-tool independence in README.
- [x] 1.3 Implement project inventory and ownership verification. Test stopped, partial, conflicting and duplicate members, legacy volumes, external consumers, network attachments, mismatched checkouts, changed endpoints and incomplete evidence. Assert zero mutations on conflicts. Document the ownership boundary and concurrency limits in `docs/DESIGN.md` and review host-helper DOX.

## 2. Observe services and retained storage

- [x] 2.1 Add `status` and a shared readiness check. Verify per-service state, health, incomplete fleets, split physics, absent projects, actual TCP/UDP publications, missing SIH exports and ready-only success with recorded inspections.
- [x] 2.2 Add `logs` with service labels and bounded snapshots. Test default and explicit tail limits, stopped and missing containers, both output streams, failed reads and refusal to expose unrelated logs. Document inspection commands and exit behavior.
- [x] 2.3 Add `runs` and document the distinction between inventory and historical records. Verify empty, retained, unknown, single, fleet, SIH and split layouts, correct mount roots, shared physics deduplication and no volume access or helper creation.

## 3. Start prepared deployments

- [x] 3.1 Generate and validate a temporary CLI-only override. Test resource labels, unchanged direct files, selected service lists, exported settings, input checks, missing local images, unsupported Compose options, conflicting storage, unused fleet volumes and cleanup of temporary files. Confirm failure before creation on invalid preflight.
- [x] 3.2 Create without builds, pulls or replacement; verify launch ownership, IDs, images and mounts before starting by ID in dependency order. Test name races, partial creation, changed images, foreign replacements and existing running or stopped deployments. Assert no implicit validator, teardown or adoption.
- [x] 3.3 Wait for verified health and report observed connection instructions or targeted recovery commands. Cover every selection, localhost/LAN, custom ports, timeout, interruption, startup failures and partial readiness. Check README examples and shell-safe follow-ups against the fake.

## 4. Retire deployments without deleting data

- [x] 4.1 Add `stop` and test vehicle-before-physics shutdown, configured grace, stopped and absent selections, changed IDs, missing launch inputs and shutdown failure. Verify containers, network, volumes and unrelated workloads remain intact.
- [x] 4.2 Add `down` and verify only stopped owned container IDs and the matching unused network ID are removed. Test partial starts, interrupted cleanup, external attachments, repeated teardown and reuse of retained storage. Document stop versus down, next launch, fresh/resume limits and rollback; update changelog and relevant DOX.

## 5. Integrated offline verification

- [x] 5.1 Exercise simulated `up → status → logs → stop → down → runs → up` workflows for all selections, including explicit project overrides, shell changes and collisions with direct automation. Verify exact action traces and preserved sentinels. Run both host unittest suites with no live Docker access and check existing CLI regressions.
- [x] 5.2 Verify syntax, LF, local documentation links, README shell blocks, project/service mappings, DOX alignment, `git diff --check`, untracked artifacts and strict OpenSpec validation. Record host-only evidence and explicitly list unperformed Docker-dependent checks before requesting review.

## Workflow follow-up

- While the shared test is active, do not invoke real Docker, Compose, Buildx, listener probes, containers or daemon/WSL changes. After restrictions are lifted and separately authorized, qualify real merged configuration, labels, create/start ordering, health, endpoint access, graceful stop and volume retention with isolated projects and free ports. Fake results do not establish live support.
- Request explicit approval before synchronizing and archiving. Verify the accepted delta, archived records and preservation of earlier work. Commit only on request.

## Verification evidence (host only)

- All six commands initially failed with `invalid choice`. The disposable checkout's isolated PATH rejected a forbidden fake command. The CLI tests use simulated Docker responses, not an engine.
- The static comparison caught a shared fixture and implementation error: fleet services target 5760, 5770 and 5780 internally. After reproducing missing status bindings and `sitl-1: unexpected port mapping`, the fixture now reads those mappings from `compose.sitl.yml`. The corrected checks passed for all seven selections, including mount roles, run roots, shutdown grace and endpoint targets.
- Ran the six README lifecycle commands against the fake. Additional mocked checks covered starting → healthy, starting → exited and interruption during removal. The interruption regression also caught and fixed a blank message on SIGTERM during startup.
- The final CLI suite passed 80 tests after the fleet fix (170 host tests total). All seven simulated `up → status → logs → stop → down → runs → up` workflows checked explicit project selection, changed shell settings, ID-scoped action traces, unchanged unrelated resources and retained volumes.
- Passed 90 runtime host tests, Python and shell syntax, LF and JSON checks, 35 local links, 22 README shell blocks, six static direct Compose selections, whitespace checks and strict OpenSpec validation. Reviewed root, scripts, documentation and OpenSpec DOX. No runtime, base Compose, historical audit or accepted specification changes.
- Shared-workstation restriction: no real Docker, Compose (including config), Buildx, host listener probes, builds, pulls, validation containers, simulations, client connections or daemon/WSL changes. Label merging, actual Docker metadata, signals, readiness, retention and connectivity remain unqualified on a live engine.
