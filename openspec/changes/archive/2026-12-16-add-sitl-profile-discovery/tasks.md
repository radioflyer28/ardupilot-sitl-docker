# Tasks

## 1. Discover profiles without Docker

- [x] 1.1 Add host command tests for the missing `./sitl` interface. From the repo and another working directory, exercise help, `profiles` and invalid arguments with Docker absent or a recording fake. Verify the tests initially fail for the missing entrypoint and require zero Docker calls.
- [x] 1.2 Implement the executable `sitl` and shared host catalog under `scripts/`. Verify help, exit 2 for unsupported usage, all four profile names, six file mappings, single versus fleet services and combined versus split defaults. Cover the extensionless executable in `.gitattributes` and the LF check; verify executable mode and LF in Git.
- [x] 1.3 Add the offline command and Python prerequisite to `README.md`. Check the example in a clean environment and align root, scripts and test-owner DOX with the new files and checks.

## 2. Inspect selected runtime images

- [x] 2.1 Add recording-fake tests at `./sitl images` for present, missing and unset or empty SIH selections. Verify exact exported references, context, IDs, shared fleet tags, both physics services, no inspection of a suggested SIH tag and no listing of unrelated or build-only images.
- [x] 2.2 Implement Compose-based service resolution and local image inspection. Verify successful inventories exit 0 even with expected gaps. Check call logs for one inspection per distinct reference and only read-only operations. Confirm a sentinel run directory and user configuration remain unchanged.
- [x] 2.3 Exercise missing tools, inaccessible daemon, denied inspection, timeout, invalid render, unexpected services and unrecognized responses. Verify exit 1, stage-specific errors on stderr, no traceback or false missing result, and preservation of independent inventory rows where possible.
- [x] 2.4 Document `images`, export-only selection, the SIH suggestion, outcomes and exit codes in help and the short operator path. Check examples against fake output, explain why presence is not qualification in `docs/DESIGN.md`, and update `docs/CHANGELOG.md` and affected DOX.

## 3. Verify integration

- [x] 3.1 Extend host CI to run the CLI tests and compare the catalog and image mappings to real config-only renders of all six bases, including overrides and ignored implicit `.env` values in an isolated fixture. Retain existing storage, model, overlay and both binding checks. Verify CI needs no daemon; update `.github/AGENTS.md` for changed checks.
- [x] 3.2 Run the complete local host workflow, command examples, link and whitespace checks and strict OpenSpec validation. Record results and DOX review here; separate any real local image inspection from mocks. Do not build, pull or start containers for discovery.

## Verification evidence

- The offline tests first failed because the entrypoint was absent. Inventory tests then failed before image inspection was implemented. All 7 CLI tests and 90 existing host tests passed in the local workflow with Docker pointed at a nonexistent socket. The recording fake covered shared references, missing and unconfigured selections, launch-free discovery, timeouts and independent failures.
- Real Compose configuration renders matched the six layouts, ignored the fixture's implicit `.env` and honored exported overrides. Localhost and LAN storage, port, overlay and model checks passed. Python and shell syntax, LF, JSON, 33 local links, 21 README shell blocks, 6 documented Compose selections, whitespace and strict validation passed. A temporary Git index confirmed `sitl` mode 100755 and LF.
- Separately, read-only inspection in the default context found the configured Copter base and combined Copter JSBSim image. With SIH unset the row was unconfigured; explicitly selecting `px4-sih:sihsim-quadx-v1.16.0` reported missing. A nonexistent socket produced unknown results and exit 1. No builds, pulls, containers or live qualification. Local workflow results do not establish a GitHub Actions run.
- Reviewed root, scripts, automation, documentation and OpenSpec ownership. Updated the first three for command and CI responsibilities. Existing documentation and OpenSpec procedures still apply. The audit and runtime qualification history remain unchanged.

## Workflow follow-up

- After review, implementation and verification, synchronize the accepted requirements and verify the archived change.
