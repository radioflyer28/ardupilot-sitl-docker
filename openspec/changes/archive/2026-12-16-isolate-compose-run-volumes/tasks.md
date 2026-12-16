# Tasks

## 1. Isolate default projects and retain explicit access

- [x] 1.1 Reproduce M1 / F01 using `docker compose -f <base> config --format json` for all six files with no project override or implicit `.env` and `PX4_SIH_IMAGE=px4-sih:config-only`. Capture the shared project and the three overlapping volume keys. Confirm the SIH-first refusal with `RunDirectory` in temporary storage only.
- [x] 1.2 Add a configuration-only regression to the existing Compose CI check. Demonstrate that the baseline fails the six-project and ten-volume assertions. Check actual named mounts, three independent fleet roots and the split physics writer/read-only consumer pair.
- [x] 1.3 Add the six specified base project names. Verify the regression passes for localhost and LAN, with unchanged publications, service mounts, managed roots, images and volume keys. Compare each of the four model overlays and the qualification overlay with its base.
- [x] 1.4 Cover `COMPOSE_PROJECT_NAME`, conflicting `-p` and explicit legacy project selection in the same check. Compare rendered names and mount targets against pre-change explicit-project renders; verify that distinct overrides isolate two instances of the same deployment.
- [x] 1.5 Update `README.md`, affected profile references, `docs/DESIGN.md`, `docs/CHANGELOG.md` and owning DOX as needed. Check local links and render matching start/stop file sets. Verify guidance covers old project discovery, ambiguous data, rollback, same-engine checkouts and unchanged fresh/resume limits.

## 2. Verify the complete transition

- [x] 2.1 Run the host regression suite and the full configuration-only CI matrix. Confirm the unowned-root guard still rejects incompatible storage without removing its contents. Run `git diff --check` and review the final DOX and spec against the rendered results.
- [x] 2.2 Report the qualification boundary. If separately authorized, use disposable, distinct project names and free ports to check SIH → JSBSim → SIH retention, recording image IDs, retained data and cleanup results. Otherwise record live switching as unverified; explicit-project runs do not prove default naming.

## Verification evidence

- At `a32afe6` the regression found one project and six distinct run volumes. With the change, Compose v5.7.0 rendered six projects and ten distinct volumes for both localhost and LAN. All 44 before/after comparisons matched after accounting for default project, network and volume names; explicit project renders were identical.
- The local host workflow passed (Python 3.12.3, 71 tests). A temporary-directory check using the rendered mount layouts preserved SIH data across both JSBSim deployments and refused the incompatible shared root. This exercises storage logic, not Docker persistence.
- Live SIH → JSBSim → SIH switching remains unverified. No images, containers or Docker volumes were created or modified. Explicit-project qualification alone would not establish default naming.

## Workflow follow-up

- After verifying implementation and reviewing evidence, validate and archive the change. Check the resulting accepted spec and archived record.
