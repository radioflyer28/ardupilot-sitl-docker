# Tasks

## 1. Diagnose the host without changing it

- [x] 1.1 Add failing executable tests for the missing `doctor` command. Use an isolated PATH and recording fakes with an explicit read-only command allowlist. Assert help works offline and invalid profiles, misplaced flags and conflicting flags return 2 before any Docker call.
- [x] 1.2 Add the parser, scope selection, bounded command checks and summary. Test from another working directory with Docker absent, client-only, malfunctioning context, unreachable endpoint, non-Linux server, unavailable Compose, no wait support, malformed output and timeouts. Check stage-specific messages, skipped dependencies, independent results and exit 1 for required failures.
- [x] 1.3 Implement Linux and WSL host identification and endpoint-aware guidance. Test simulated WSL distribution, local socket, non-default context and remote override cases; verify no unsupported root-cause claim. Add concise README checks for Docker Desktop status versus per-distro access and verify help and examples against fake output.

## 2. Report advisories and selected runtime requirements

- [x] 2.1 Add nonblocking Buildx, selected builder, optional tool and host storage checks. Test F05-compatible builder cases, missing `zstd` and MAVProxy, absent parents, path overrides, read-only and full filesystems. Assert advisory-only reports return 0 and no directories or test files are created by doctor. Document the limits in `docs/DESIGN.md`.
- [x] 2.2 Share M2.1 rendering and inventory evidence without parsing CLI output. Verify all six base layouts, explicit exported overrides, ignored implicit `.env`, repeated references and unset SIH using fixtures. Rerun existing `profiles` and `images` contract tests. Confirm general inventory gaps warn while targeted missing, unconfigured and unknown required references exit 1.
- [x] 2.3 Check only selected services and their applicable host inputs. Cover single versus fleet, both JSBSim topologies, absent split physics, invalid render, unreadable bind, mapped PX4 plan files, container-only paths and remote visibility. Verify no unrelated layout, build-only base or named volume is inspected. Document selection, examples and exit behavior in help and README.

## 3. Assess possible endpoint conflicts passively

- [x] 3.1 Add fixture tests for TCP versus UDP, localhost versus LAN, wildcard overlap, port overrides, fleet-only publications and already-running workloads. Verify no binding, outbound probe, container operation or process termination is attempted, including on failure.
- [x] 3.2 Report selected published endpoints and passive advisories. Test unavailable socket evidence, partial Windows visibility and remote contexts without querying real workloads. Verify uncertain evidence never guarantees a free port or changes exit 0 by itself. Document limitations in README and record the command in the changelog.

## 4. Verify the integrated contract

- [x] 4.1 Run host unit tests, syntax, line-ending, documentation, whitespace and strict OpenSpec checks. Verify every command path against the recording allowlist, bounded failures and unchanged sentinel data. Review root and affected child DOX. Record the actual evidence here, separating simulated results from any deferred qualification. While the shared test is running, use offline checks only and explicitly record skipped Docker-dependent checks; never restart Docker Desktop, Docker daemons or WSL.

### Verification evidence

- Host-only unittest discovery passed: 90 tests under `docker/` and 27 under `scripts/` (20 doctor, 7 discovery). The executable tests used isolated PATHs and recording fakes for Docker and `ss`. Checked the subprocess call sites against the allowlist, including help-only `compose up --help`, unbootstrapped builder inspection and filtered listener listings.
- Simulated Linux/WSL and endpoint failures, a five-second timeout, six base layouts, image and input gaps, passive TCP/UDP overlaps and missing evidence. Verified usage and failure exits, no socket construction in the passive comparison and unchanged sentinel files. These are fixture results, not observations of active workloads.
- Python and shell syntax, LF, checked-in JSON, 34 local documentation links, 21 README shell blocks, static pairing of documented starts and stops, tracked and untracked whitespace and strict OpenSpec validation passed. Reviewed root, scripts, docs, automation and OpenSpec guidance. No state migration.
- Shared-workstation restriction: skipped all real Docker, Compose (including config-only renders and `.github/check-compose.py`), Buildx, image, running-container and host listener checks. No firmware or live qualification, restarts, settings changes or container/volume operations.

## Workflow follow-up

- After implementation, verification and review, synchronize the accepted requirements and verify the archive.
