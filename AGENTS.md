# Working on SITL Docker images

## Before editing (DOX)

1. Run `git status --short --branch`. Identify existing user work and the paths
   you expect to touch. Preserve unrelated changes, including untracked files.
2. Read this file and every `AGENTS.md` from the root to each target in this
   session. Follow the Child DOX Index recursively and check the actual directories.
   Repeat when scope expands. These are binding contracts: the closest file controls
   local details; no child may weaken DOX.
3. Trace the affected workflow from its documented command through the relevant
   script, Dockerfile, Compose file, entrypoint or helper and tests. Use `README.md`
   for operator expectations and `docs/DESIGN.md` for rationale. Check the
   implementation before treating an example or proposal as current behavior.

## Change workflow

- **Track the request.** Use the `todo` plugin for multi-step work and task lists.
  Capture new requirements as they arrive. Keep one item in progress, mark it
  complete only after verification, and record blockers instead of claiming success.
  For audit work read `docs/2026-12-16_audit.md` §7 and the relevant finding.
  Reference the milestone and finding ID (e.g. `M1 / F01`) in the task. Recheck
  against HEAD; the dated audit is evidence, not a live checklist or authorization
  to implement every proposal.
- **Scope the change.** Use repository-local OpenSpec for meaningful behavioral
  or architectural changes, including changes to profiles, persistent state,
  defaults or public interfaces. Read `openspec/AGENTS.md` before planning or
  applying one. Keep one independently reviewable change per proposal. For
  routine maintenance, formatting or trivial corrections, state the expected
  result and check instead. Keep deferred work in `docs/FUTURE_WORK.md`.
- **Get approval.** Present the validated proposal, requirements, design and
  tasks for review. Stop until the user explicitly requests implementation.
  Revisit approval if scope or compatibility changes during implementation.
- **Reproduce and test.** For defects, capture the smallest failing command or
  regression test first. Prefer a test at the interface users invoke. If a live
  dependency is unavailable, state the limitation rather than claiming reproduction.
- **Implement together.** Align defaults, packaging, examples and tests in the
  same change. Share common behavior while keeping family-specific contracts
  explicit. Leave unrelated refactors out. Treat review, audit and cleanup
  assessments as read-only unless changes are requested.
- **Close the change.** Verify acceptance criteria, update affected docs and
  DOX, then validate and archive the completed OpenSpec change before a requested
  commit. `todo` tracks active work; keep the durable plan in OpenSpec, not in
  a second tracker. Tool installation and global configuration require approval.

## Docker work on a shared workstation

- For connection failures check `docker version` (Client **and** Server),
  `docker context show` and `docker buildx inspect` in the user's shell. On WSL,
  distinguish the Windows engine from per-distro integration. For derived builds,
  check the exact base tag and builder before suggesting registry login.
- Prefer config-only checks. Treat firmware builds, pulls, live runs, registry
  pushes and machine-wide Docker/WSL changes as opt-in. Check ports, disk, local
  tags and project names first. Do not overwrite user tags.
- Isolate live checks with a unique Compose `-p`, free ports and a new ignored
  output directory. Reuse the same project and file arguments for cleanup. Remove
  only resources created by that check. Never prune shared Docker state or delete
  user volumes to resolve an ownership error. Report cleanup failures.
- Before removing apparently unused files, trace Docker `COPY`, entrypoints,
  shell hooks, dynamic imports, tests, examples and documented external callers.
  Distinguish generated output from source and retained evidence. A search with
  no hits is not proof that deletion is safe.

## Project Contracts

- This repository builds and documents Docker images for pre-built SITL
  runtimes. ArduPilot SITL is the mature primary path; PX4 is a sibling family
  with SIH and experimental JSBSim paths. Runtime images run SITL; they do not
  rebuild the autopilot after startup.
- Record the effective ArduPilot Waf targets outside the upstream tree in the
  runtime image. Do not mask single-target defaults with fixed vehicle/frame
  environment values. `env.list` intentionally selects Copter/quad.
- Treat `./ardupilot` as an external checkout. Do not edit it unless the user
  explicitly asks for upstream ArduPilot changes. It contains its own
  `AGENTS.md`.
- Keep generated or heavy artifacts out of git by default, including
  `.buildx-cache/`, `dist/images/`, `configs/generated-frames/`, and local
  `artifacts/` run directories.
- Managed autopilot runtimes own one vehicle and one writable run root. Keep read-only
  inputs separate from `work/` and archived `history/`; never clear an unowned
  nonempty directory. Shared fresh/resume semantics must not imply identical
  ArduPilot and PX4 readiness capabilities.
- Keep a distinct stable project `name` on each base Compose file. Overlays
  inherit the base project. Preserve explicit project selection and existing
  volume keys and mount layouts so operators can reach retained runs.
- Keep Dockerfile COPY sources and `.dockerignore` allowlists aligned when adding
  runtime helpers; packaging tests must exercise installed entrypoints, not only
  mounted source helpers.
- Keep `.gitattributes` covering every copied-then-executed file type. CRLF in a
  shebang makes the kernel ask `/usr/bin/env` for `bash\r`, so containers exit
  127 on a Windows/WSL clone with `core.autocrlf=true`.
- Keep checked-in config bundles small and example-oriented. Use
  `scripts/populate-config-bundles.py` for full generated catalogs.
- Keep `README.md` a short operator path: prerequisites → build/load → start →
  wait for health → connect → inspect → stop and retain data. Link to existing
  references. Defer extensive new guides until the audit milestones are addressed.
  Keep proposals out of current usage. Put rationale in `docs/DESIGN.md`,
  research indexes in `docs/RESEARCH.md`, backlog in `docs/FUTURE_WORK.md`,
  release notes in `docs/CHANGELOG.md` and session history in `docs/SESSION_SUMMARY.md`.


## Verification

Use the narrowest relevant checks. `.github/workflows/checks.yml` runs host-only
PR checks without firmware/image builds or live containers:

- README/examples: check local links, shell syntax, image prerequisites, paths,
  tags, ports and matching start/stop commands. Render each affected Compose
  project; verify volume names across profiles and both localhost/LAN settings.
- Dockerfile edits: `docker buildx build --check -f Dockerfile .` with the
  affected file. Account for possible base-image resolution before running.
- Release script edits:
  `for script in scripts/*.sh; do bash -n "$script"; done`
- Python helper edits:
  `python3 -m py_compile sitl scripts/*.py docker/*.py`
- Runtime configuration/lifecycle/protocol edits:
  `python3 -m unittest discover -s docker -p 'test_*.py'` and
  `for script in docker/*.sh; do bash -n "$script"; done` and
  `for script in docker/px4-rc.*; do sh -n "$script"; done`
- Config bundle edits:
  `python3 -m json.tool configs/frames/arducopter-quad/vehicleinfo.json` and
  `python3 -m json.tool configs/frames/arduplane-plane/vehicleinfo.json`
- Host CLI: `python3 -m unittest discover -s scripts -p 'test_*.py'`.
  Use isolated recording fakes for preparation and lifecycle tests. Real
  builds, validation and lifecycle mutations require separate permission.
  Preserve independent Docker/Compose automation: the CLI must not adopt
  existing deployments or delete retained volumes.
- Line-ending edits: `git ls-files --eol -- sitl '*.sh' '*.py' 'Dockerfile*' '*.yml'`
  must report no `i/crlf` or `w/crlf` entries.
- Compose edits: `python3 .github/check-compose.py` checks project and volume
  isolation, mounts, overlays, project overrides, localhost/LAN bindings and
  host discovery's image selections.
- Live firmware/image/Compose qualification: use the opt-in commands and exact
  tested-version boundaries in `docs/RUNTIME_QUALIFICATION.md`.

Docker access may require permission. Separate host mocks, mounted helpers,
installed images, Compose and real client results. Record exact firmware, image
IDs and profiles for live checks. A pass at one level does not establish another.

## DOX maintenance and closeout

1. Every meaningful change requires a DOX pass. Recheck affected paths against
   their contracts. Update the nearest owning `AGENTS.md` when scope, ownership,
   structure, procedures, inputs, outputs, permissions, constraints, side effects,
   artifacts, preferences or quality expectations change. Update parents and
   children when their rules or indexes change, including DOX file moves, additions
   and deletions. Remove stale or contradictory instructions.
2. The root owns shared rules and preferences. Give each durable subtree with
   distinct responsibilities or standards a child `AGENTS.md`. Explain direct
   child ownership and what stays in the parent. The nearest file plus ancestors
   must suffice to understand local work, materials, assets and records.
3. Child sections in order: Purpose, Ownership, Local Contracts, Work Guidance,
   Verification, Child DOX Index. Leave guidance or verification empty without
   real standards or checks. Keep rules concise and operational, not a diary;
   avoid duplication across levels.
4. Verify every acceptance criterion. Run `git diff --check` and recheck the
   working tree. Report paths changed, checks and results, skipped checks,
   remaining risks, migration steps and which docs stayed unchanged and why.
   Distinguish a workaround from a fixed defect. Commit or push only on request.


## User Preferences

- Deployment targets an office workstation and local LAN, never the public
  Internet. LAN reachability in PX4 host-network mode is intentional; do not
  impose firewall configuration as a runtime prerequisite for this deployment.
- Default host-facing Docker publications to localhost for both runtimes; keep
  LAN access an explicit `SITL_BIND_ADDRESS` opt-in. Preserve container-internal
  listeners needed for Docker forwarding rather than binding them to loopback.
- Preserve expected localhost and LAN client connectivity. Do not add security
  restrictions that break these connections or change bind/publication defaults
  without an explicit request; explain trade-offs instead of silently locking down.
- Default single-vehicle ArduCopter/JSBSim and PX4/JSBSim to one combined container with an
  isolated physics Python environment; retain the explicit two-container option.
  Share adapter/model logic and qualify both deployment lifecycles.
- Keep custom external-physics adapters in project-owned code outside
  `./ardupilot`; prefer existing upstream interfaces over an ArduPilot fork.
- Keep generated SITL/GCS telemetry and runtime state out of commits through
  `.gitignore`; preserve intentional parameter/config inputs under `configs/`.


## Child DOX Index

- `.github/AGENTS.md`: lightweight GitHub Actions checks and automation constraints.
- `configs/AGENTS.md`: runtime SITL config bundles and generated catalog rules.
- `docker/AGENTS.md`: runtime configuration, lifecycle/state, artifact upload
  helpers and regression/live qualification tests.
- `docs/AGENTS.md`: design, research, audit evidence, qualification and backlog.
- `openspec/AGENTS.md`: local change planning, approval, validation and archival.
- `scripts/AGENTS.md`: host CLI lifecycle, builds, validation and config generation.

The root `sitl` executable dispatches host commands to `scripts/` without
requiring installation. Keep it executable with LF endings.

Root-owned files include `Dockerfile`, `Dockerfile.px4-sih`, `Dockerfile.jsbsim`,
`compose.jsbsim.yml`, `compose.jsbsim-models.yml`, `compose.jsbsim-split.yml`,
`compose.jsbsim-split-models.yml`, `README.md`,
`compose.sitl.yml`, `compose.px4-sih.yml`, `Dockerfile.px4-jsbsim`,
`compose.px4-jsbsim*.yml`, `env.list`, `.dockerignore`, `.gitattributes`, and
`.gitignore`.
Both split model overrides use the `physics` mount defined in
`compose.jsbsim-split-models.yml`; keep the PX4 filename as a compatible entrypoint.
