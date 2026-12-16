# Tasks

## 1. Preserve the release model in the runtime image

- [x] 1.1 Reproduce F02 with a mocked `scripts/build-px4-sih-image.sh sihsim_airplane v1.16.0` and a config-only SIH render with `MODEL` unset. Add failing host checks for the runtime-stage default and Compose forcing quad-X; show both fail independently before fixing them.
- [x] 1.2 Exercise all six accepted models using isolated output paths and mocked Docker/export commands. Verify model arguments, normalized tags and archive stems, unchanged release versus main build targets, and status 2 with no Docker call for an unknown model.
- [x] 1.3 Move model defaulting into the runtime stage of `Dockerfile.px4-sih`. Use stage-aware packaging assertions to verify the argument is in scope before use, the environment retains it, the omitted-argument default is quad-X and firmware compilation stays model-independent.
- [x] 1.4 Extend the fake-native PX4 tests in `docker/test_runtime.py`. Control both model variables explicitly and verify the recorded native environment for image inheritance, empty values, a native override, competing overrides and the final quad-X fallback.

## 2. Align Compose selection and operator guidance

- [x] 2.1 Update `compose.px4-sih.yml` and `.github/check-compose.py`. Render missing, empty and explicit `MODEL` with a conflicting host `PX4_SIM_MODEL` and no implicit `.env`. Verify inheritance or the requested override, unchanged F01 storage and ports, and no SIH model leakage into either PX4 JSBSim deployment or its derived image defaults.
- [x] 2.2 Update `README.md`, `docs/PX4_SIH.md`, `docs/DESIGN.md`, `docs/CHANGELOG.md` and affected DOX. Check links, release/tag examples, model precedence, old-image workaround, mixed-version rollout, rollback and experimental model limits against the tested behavior.

## 3. Check integration and report evidence

- [x] 3.1 Run the local host workflow including the full regression suite and Compose matrix. Check shell syntax, whitespace and strict OpenSpec validation. Record results separately from installed-image evidence.
- [x] 3.2 Record the qualification boundary. Only with separate permission for applicable checks, run Dockerfile checks that may resolve bases, build isolated quad-X and non-quad images, inspect image defaults and verify direct and Compose selection without the qualification helper's forced `MODEL`. Report exact image IDs and any unverified paths; do not overwrite existing tags.

## Verification evidence

- Before the fix, independent checks caught both the missing runtime-stage argument and Compose forcing quad-X. Afterward, all 74 host tests passed, including mocked release/export checks for all six models on `main` and `v1.16.0`, plus a fake-native test of SIH precedence.
- Compose v5.7.0 passed the nine model renders and the full storage, overlay, override and binding matrix. The local host workflow, links, README shell syntax and strict OpenSpec validation passed.
- No permission was given for base resolution, image builds or live runs. Dockerfile checks requiring registry access, installed image metadata and direct/Compose firmware startup remain unverified. There are no tested image IDs for this change.

## Workflow follow-up

- After implementation, verification and DOX review, validate the change, sync its requirements and verify the archive.
