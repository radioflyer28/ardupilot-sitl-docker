# Design

## Context

See [proposal](proposal.md) and the [deployment contract](specs/compose-run-storage/spec.md). At `a32afe6`, the three PX4 files share `px4-runs`. SIH mounts it at `/artifacts` and manages `run/`; JSBSim manages the mount itself at `/home/px4/runs`. A temporary `RunDirectory` check reproduced `refusing unowned nonempty run directory` in that order. The marker check is correct.

Compose also resolves both ArduCopter JSBSim vehicle volumes to the same `autopilot-runs` and both families' split physics volumes to the same `physics-runs` within the old project. These are observed aliases, not additional reproduced startup failures.

## Goals / Non-Goals

**Goals:** Make switching base files safe by default while keeping explicit project commands and the original on-disk layout usable.

**Non-Goals:** Automatically identify the writer of mixed historical data, isolate identical explicit project names, separate service selections within one base file, or change runtime state policy.

## Decisions

1. Set a literal top-level `name` on each base file using the contract table. Leave overlays unnamed. Unlike a README-only `-p` convention, this also covers direct `docker compose -f ...` usage and scopes service and network identities. The existing qualification scripts already supply unique project names.
2. Keep volume keys, mount targets, access modes and managed roots unchanged. Renaming keys would break legacy `-p` reuse; global volume names would bypass project isolation. Normalizing the SIH layout would require a separate data transition and would not isolate compatible but unrelated runs.
3. Extend the existing Compose configuration check in `.github/workflows/checks.yml`. Compare actual resolved names and service mounts, not YAML strings. Count each named volume once per deployment, including the intentional read-only physics consumer. Check defaults without inherited project settings, then test environment and CLI overrides separately.

## Risks / Trade-offs

- Same deployment on two checkouts of one engine → use distinct `-p` values for independent runs. The same applies to single-vehicle and fleet runs of `compose.sitl.yml`; keep the README's distinct examples.
- An existing project may already use a proposed default, including the README's PX4 examples → inspect before starting. Use a new name if ownership is uncertain. A new default is not a guarantee of empty storage.
- Reusing one override across deployments defeats isolation → check shell and `.env` settings, especially `COMPOSE_PROJECT_NAME`. Stop the previous deployment before reusing its host ports.
- Retained data can look missing after upgrade → document the old project selection before the first new `up`. Reattaching storage is not the same as resuming state: fresh starts archive prior work and JSBSim remains fresh-only.

## Migration Plan

1. Before upgrading, record the old project, ordered `-f` arguments, required environment and volume names from `docker compose ls -a` and the old `docker compose ... config --format json`. For stopped projects inspect `docker volume ls` and `docker volume inspect <volume>` for Compose project and volume labels. Labels alone cannot distinguish profiles that reused an old key.
2. With the original environment, stop the matching project using `docker compose -p <old> -f <base> [overlays] down` without volume removal. Check the new rendered project and volumes before starting. Leave ambiguous or mixed storage untouched and choose a separate project.
3. To keep using verified matching storage, supply `-p <old>` and the same file set on every command. Compare the rendered volume names with the recorded names first. Otherwise use the new default or a unique project; no data is copied.
4. To roll back, stop the new project with its actual name and matching files, retain both sets of volumes, restore the previous Compose files and select the recorded old project explicitly. Newer data remains in its own project; rollback does not merge histories.
