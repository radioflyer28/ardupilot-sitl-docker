# Tasks

## 1. Select the deployment and define the command boundary

- [x] 1.1 Capture the missing `build` and `validate` commands with executable-level failing tests. Use a temporary checkout, isolated PATH, strict recording fakes, synthetic IDs and retained-data sentinels. Prove unexpected tool calls fail the tests and no real engine, builder, registry or host workload is used.
- [x] 1.2 Add parser dispatch and share base deployment selection with doctor. Verify offline help, another working directory, all valid layouts and rejected missing/unknown profiles, cross-command flags, `build --fleet`, non-JSBSim `--with-base` and incompatible selections. Check usage exit 2 with no tool calls or writes. Document valid combinations in help and rerun discovery and doctor regressions.

## 2. Prepare documented local images

- [x] 2.1 Map the six layouts to the documented release and target recipes. Compare tags, image variables and stages with checked-in Compose files, Dockerfiles, SIH example and release commands offline. Test conflicting selected overrides, unrelated exports, local context and Linux engine failures, and missing build tools or unusable required storage.
- [x] 2.2 Inspect all outputs before builds. Test exact absence versus denied, malformed and timed-out inspections, complete reuse without Buildx, partial split reuse, a tag appearing before a write and explicit `--rebuild`. Verify no implicit replacement or cache deletion and no unsupported freshness claims.
- [x] 2.3 Invoke both existing release wrappers with controlled local-only settings in the checkout. Test the real wrapper scripts against fake Docker, with conflicting release environment variables, paths containing spaces, build failures and changed or missing post-build IDs. Verify no registry push, archive, `zstd` or automatic validation, and print the SIH export and matching next command. Document local effects and reuse in README.
- [x] 2.4 Gate each JSBSim autopilot build on the exact local release and F05 preflight. Test both families with and without `--with-base`, unsuitable builders, unknown or absent bases, failed release or reinspection and existing bases with `--rebuild`. Assert the preflight runs after prerequisite creation and before derivation, with no build on a blocked gate and no bootstrap, context change or fallback pull.
- [x] 2.5 Execute only pending combined or split Buildx targets. Verify exact files, arguments, local loads and order for both families, including simulator-only work without a firmware base. Check fresh IDs, retained partial outputs and nonzero failures. Add concise JSBSim examples and explain fixed recipes, direct alternatives and tag replacement risks in README and design; rerun the documented F05 gate tests.

## 3. Check installed configuration without launching a deployment

- [x] 3.1 Resolve only selected services with exported-variable Compose rendering. Use fixtures for all six layouts, single/fleet, conflicting implicit `.env`, explicit image overrides, SIH unset and model precedence. Verify missing/unknown images, unsupported renders, absent inputs and unverified remote binds fail before any container; no Buildx, health wait, free port or build-only base is required.
- [x] 3.2 Invoke installed `--validate` by inspected ID for each selected autopilot. Assert exact argument arrays, merged per-service settings including empty values, read-only PX4 `/configs`, no helper mounts, network, health check, port, pull or state volume. Verify split physics is presence-only and never executed, fleet checks use distinct identities and no project starts. Document validation examples, trusted images and coverage limits in help and README.
- [x] 3.3 Test per-service success, family-specific output, malformed success, rejection, skipped services, interruption and timeouts. Verify removal or report uncertainty using fake IDs and labels, including missing and mismatched ownership, cleanup failures and unrelated active containers. Check exits 0/1, useful diagnostics, unchanged sentinels and no unrelated cleanup. Record the isolation rationale in design and the commands in the changelog; update owning DOX for host helpers and tests.

## 4. Verify the integrated operator path

- [x] 4.1 Exercise build → printed next command → validation using recording fakes across all profiles and layouts. Run both host unittest suites, shell/Python syntax, LF, JSON, local documentation and whitespace checks, DOX review and strict OpenSpec validation. Record results and skipped checks here. While the shared test is active, do not invoke real Docker, Buildx, Compose (even config-only), installed images or live services, and never restart Docker Desktop, daemons or WSL.

### Verification evidence

- Before implementation both new commands failed as invalid choices. After implementation, host unittest discovery passed 90 tests under `docker/` and 53 under `scripts/` (26 new preparation tests, 27 discovery and doctor regressions). Both suites ran with bytecode disabled.
- In temporary checkouts the release wrappers and F05 gate ran against an isolated recording fake. All six layouts followed the printed build-to-validation command, including the SIH export. Covered tag reuse, partial split work, prerequisite and output failures, explicit rebuilds, and matching selected image IDs and arguments. No real images were built.
- Fake validator runs covered single and fleet environments, read-only inputs, per-service failure, wrong-family or malformed output, and missing or mismatched cleanup ownership. Timeout, keyboard interruption and termination were simulated. Sentinels were unchanged. Split physics was checked for presence only.
- Python and shell syntax, LF, checked-in JSON, 34 local documentation links, 21 README shell blocks, static start/stop pairing, whitespace and strict OpenSpec validation passed. Reviewed root, scripts, docs and OpenSpec guidance. Existing M2.1 and M2.2 accepted specs and archived records were preserved.
- Shared-workstation restriction: skipped all real Docker, Buildx, Compose renders (including `.github/check-compose.py`), image inspection, builds, installed-image validation and live qualification. No daemon, Docker Desktop or WSL changes. Host-only results do not establish real builder visibility, installed outputs or container cleanup.

## Workflow follow-up

- After implementation review and approval, synchronize the accepted requirements and verify the archive.
- Only after the shared restriction is lifted and separate permission is granted, compare actual Compose renders and qualify installed validators and builds in isolation. Check disk, tags and existing workloads first; never overwrite user tags. Record exact versions, IDs, profiles and cleanup outcomes separately from host-only evidence.
