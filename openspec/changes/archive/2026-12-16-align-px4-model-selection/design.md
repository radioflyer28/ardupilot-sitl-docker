# Design

## Context

At `c43babe`, a mocked local release build for `sihsim_airplane v1.16.0` passed `--build-arg PX4_SIM_MODEL=sihsim_airplane` and tagged `px4-sih:sihsim-airplane-v1.16.0`. The argument is declared only in the builder. The independent runtime stage hard-codes quad-X. A config-only render of `compose.px4-sih.yml` with that tag supplied `MODEL=sihsim_quadx` for both missing and empty input.

`docker/px4-sih-entrypoint.sh` delegates managed launches to `docker/run-px4-sih.sh`. Its existing SIH precedence already matches the [selection contract](specs/px4-sih-model-selection/spec.md). The host fixture in `docker/test_runtime.py` explicitly sets quad-X, as does `docker/qualify-compose.py`; neither proves inheritance.

## Goals / Non-Goals

**Goals:** Make the image default effective in both launch paths. Keep model selection independent of the firmware target, and preserve the release command, tags, archive names and output modes.

**Non-Goals:** Compile or launch a model during the build, change the supported model list, add runtime validation for arbitrary native inputs, or certify any additional model or PX4 version.

## Decisions

1. Move the model argument from the builder to the runtime stage immediately before the model environment setting. Give it the existing `sihsim_quadx` default and persist its value in `PX4_SIM_MODEL`. Keep image `MODEL` empty. This avoids tying compilation or package installation to model selection. Do not pass the model to `make` or infer it from the tag.
2. Set the SIH Compose mapping to `MODEL: ${MODEL:-}`. An empty value falls through the existing shell expansion to the image's `PX4_SIM_MODEL`. Do not map the native variable from the host, which could erase the image setting. An in-memory render with Compose v5.7.0 changed only `MODEL` for missing/empty inputs and preserved an explicit `sihsim_hexa`.
3. Keep model-specific releases rather than moving to a single release tag. Although firmware is shared, changing the public command, image references and archive consumers would require a separate migration. No changes to `scripts/image-build.sh` or the SIH wrapper are expected.
4. Leave the derived PX4 JSBSim image's explicit reset of `PX4_SIM_MODEL` and both JSBSim deployments' `MODEL=jsbsim_quadrotor_x` intact. Check those boundaries so a non-quad SIH base cannot silently supply the JSBSim model.

## Risks / Trade-offs

- A rebuilt non-quad tag changes behavior for callers who relied on the old bug. Pin `MODEL=sihsim_quadx` if that is the intended selection.
- An old image and a corrected image can have the same tag. Inspect the actual image environment and identity, not just its name. An old Compose file can still force quad-X on a corrected image.
- A model passed to PX4 is not evidence of firmware support. Preserve experimental status and distinguish host mocks, config renders, installed-image checks and actual startup results.

## Migration Plan

Use a nonempty `MODEL` on existing images and during mixed-version rollout. For automatic selection, rebuild or obtain the corrected SIH image and use the updated Compose file. Check the image's `Config.Env` and rendered Compose environment before removing the override. Test changed models with isolated run storage, not a retained run from another model.

To roll back, select the prior image by its recorded identity, restore the prior Compose file and set `MODEL` explicitly. No persistent data conversion or volume deletion is required.
