# Design

## Context

See `proposal.md` for scope. The checkout already has a profile catalog, bounded Docker inspection, Compose JSON rendering, two release wrappers and a read-only JSBSim base gate. Neither release wrapper defaults to local-only output. The split Dockerfiles have independent `autopilot` and `simulator` targets. Only the autopilot entrypoints implement `--validate`.

## Goals / Non-Goals

**Goals:** Connect one explicit local build to the corresponding installed check. Make effects visible before work, distinguish image presence from fresh builds and expose the limits of configuration validation.

**Non-goals:** No second release system, host reimplementation of runtime parsing, new simulator modes, stateful selection, automatic launch, remote bind translation, provenance guarantee or new Python dependencies. Existing Dockerfiles, Compose files, release scripts, preflight and runtime entrypoints keep their public contracts.

## Decisions

### Select once, then separate building from running a validator

Extend the existing parser with `build <profile> [--split] [--with-base] [--rebuild]` and `validate <profile> [--fleet | --split]`. Reject invalid combinations before tool access. There is no fleet build: the three vehicles share one image. Share the catalog and deployment selection with doctor, not its formatted output or its entire prerequisite list. Use checkout-root working directories, argument arrays and bounded inspection calls. Report stage-specific errors rather than leaking whole environments or raw endpoint details. Preserve the 0/1/2 contract; propagate interruption as failure rather than success.

Use one small table of build recipes keyed to the existing deployment catalog. The table describes **what this checkout knows how to produce**, not a second source of runtime overrides. Compare it with the documented base files and release arguments in tests. Don't require a working Compose configuration, readable mission files or available ports to build an image.

| Profile | Base release and local tag | Combined target | Split targets: autopilot, simulator |
| --- | --- | --- | --- |
| `ardupilot` / `ardupilot-jsbsim` | `scripts/build-release-image.sh copter 4.6.3` → `ardupilot-sitl:copter-4.6.3` | `ardupilot-sitl:qualify-4.6.3-jsbsim-local` | `ardupilot-sitl:qualify-4.6.3-jsbsim-split`, `jsbsim:qualify-1.3.3-split` |
| `px4-sih` / `px4-jsbsim` | `scripts/build-px4-sih-image.sh sihsim_quadx v1.16.0` → `px4-sih:sihsim-quadx-v1.16.0` | `px4-jsbsim:qualify-v1.16.0-local` | `px4-jsbsim:qualify-v1.16.0-split`, `px4-jsbsim:qualify-v1.16.0-physics` |

Build rejects conflicting nonempty **selected output** overrides (`ARDUPILOT_SITL_IMAGE`, `PX4_SIH_IMAGE`, `ARDUCOPTER_JSBSIM_IMAGE`, `PX4_JSBSIM_IMAGE`, plus `JSBSIM_IMAGE` or `PX4_JSBSIM_PHYSICS_IMAGE` for split). Ignore unrelated deployment choices: a separately selected SIH runtime is not a JSBSim build argument. Always identify the fixed base when needed. In contrast, validation follows actual exported Compose selections, including trusted custom runtime tags. Do not infer firmware or a model from a tag. Print the SIH export after build or reuse, without writing `.env` or changing discovery.

### Inspect first; build only the missing or explicitly requested outputs

1. Identify the selected context and reachable Linux engine. Inspect each final tag once before writes. Classify only an exact not-found result as missing. Fail closed on denial, timeout or malformed output. Print the planned builds and reuses. If all outputs exist and no rebuild was requested, do not require Buildx, a base or any build tools. Reuse is not a freshness check.
2. For pending work check Buildx and the tools needed for those recipes, not optional client or archive tools. Inspect host space at the relevant checkout/cache destinations; fail for unavailable required storage, not an invented build-size threshold. For derived autopilot work, check the active builder against the conservative F05 local-store rule **before** potentially expensive firmware work. A simulator-only build does not need that base. Do not switch contexts, bootstrap builders or attempt corrective pulls.
3. If a derived autopilot needs a missing base, stop before any builds with the exact `./sitl build ardupilot` or `./sitl build px4-sih` command unless `--with-base` is present. Use structured inspection evidence, not the text of a failed shell helper, to decide whether creation is allowed. Reuse a present base even with `--rebuild`. For a missing base with permission, run its release wrapper, then inspect afresh. Require `scripts/check-jsbsim-base.sh <profile> <exact-base>` to pass immediately before a derived autopilot build, including after prerequisite creation. Never treat a preflight failure as permission to build.
4. Invoke the checkout's release wrappers with `IMAGE_OUTPUT=local` in a child environment. Do not inherit release overrides that redirect recipe, source, repository or export (including `DOCKERFILE`, `IMAGE_REPO`, alternate base, PX4 source/target and output settings). Preserve the active Docker context and ordinary job/cache controls. Leave direct wrappers unchanged, including their default archive behavior. The shared helper may create `dist/images` even in local mode. Stream build progress; the discovery runner's short timeout is for probes, not compilation.
5. For JSBSim use `docker buildx build --load` in the checkout with `Dockerfile.jsbsim` and explicit `ARDUPILOT_IMAGE`, or `Dockerfile.px4-jsbsim` and explicit `PX4_IMAGE` for `combined` or `autopilot`. Never rely on the historical PX4 default. Build pending `autopilot` before pending `simulator`; the latter has no firmware argument. `--rebuild` re-invokes selected final recipes; it does not force cache eviction or require the ID to change.
6. Recheck a missing destination just before writing; if another operator supplied it, do not overwrite without explicit authorization. Verify each new image by **fresh** exact-reference inspection, not a pre-build cache. Stop on the first failure and report completed work without removing images. On success list all outputs, IDs, built/reused status and `./sitl validate <profile>` with `--split` where applicable. Do not run it.

Building automatically on an inventory or validation miss would turn a check into network and disk activity. An explicit build may fetch toolchain layers, source and packages; local output does not mean an offline build.

### Run installed validation without inheriting project state

Use `render_deployment` and exact image inspection rather than `docker compose run`: the latter can create project resources, mount retained volumes and start dependencies. Use the checkout's base file and exported environment only, preserving `env.list` through Compose. Require `PX4_SIH_IMAGE` for SIH. Resolve the selected services and verify their images and applicable input paths **before** the first validator. Do not require Buildx, `up --wait`, available ports or a firmware base. Refuse unverified remote bind sources. Treat split `physics` as presence-only; its native command would start a simulation.

For each selected autopilot, in catalog order, run a short-lived `docker run --rm --pull=never --network=none --no-healthcheck ... <inspected-image-id> --validate`. Keep the installed entrypoint; never mount checkout helpers. Use the inspected ID to avoid a tag change between inspection and validation. Pass the rendered service environment as explicit key/value arguments, including empty values; do not forward the host environment wholesale or synthesize model defaults. Reject malformed or unsupported mappings rather than silently dropping configuration. For PX4 use only the existing read-only `/configs` input via `--mount type=bind` with a correctly encoded source, never a mount syntax that creates missing directories. Do not attach named volumes, publish ports, pass the regular service command or run `up`, `exec` or `down`.

Report each service and reference. Keep useful installed output: ArduPilot returns a configuration confirmation; PX4 emits JSON with optional deferred JSBSim fields. Require successful exit and recognizable family-specific validation output rather than accepting an unrelated command's zero status. Stop on failure and identify any remaining unchecked services. Do not simulate a handshake, test storage ownership, or claim readiness. Validation executes code from the selected image; operators must trust the image, including overrides.

Use a bounded per-service timeout, private temporary container ID file and unique ownership label per invocation. On interruption or timeout, terminating the Docker client alone is not proof the container exited. Verify removal, limiting any cleanup to the full ID and matching label of this invocation. Never remove by project, shared name or image. If identity or cleanup cannot be confirmed, fail and report how to inspect the uncertainty. Do not touch other workloads or their data.

## Risks / Trade-offs

- Mutable tags and concurrent writers → report IDs and recheck before writing. Docker does not provide an atomic create-only tag operation. Coordinate concurrent builds of the same tags; use direct release commands for alternate tags.
- Fixed recipes can drift → compare documented defaults, target names, service references and real wrapper arguments using offline fixtures; separately qualify real Compose and installed images only with permission.
- Effective settings differ by family → delegate to installed `--validate`. A split simulator image can be present and still be incompatible. State the untested boundary explicitly.
- Shared workstation → use isolated PATHs, temporary directories, recording fakes and static checks only during the active test. No real Docker, Compose, Buildx, image inspection, builds, validation containers, WSL or daemon changes during that period.

## Migration Plan

No migration or new installation. Retain the direct documented commands, including the existing F05 preflight chains. To roll back, revert the added CLI dispatch, helpers, tests and accompanying docs. This does not remove caches or images or undo an explicitly requested tag replacement; preserve an important existing image separately before choosing `--rebuild`.
