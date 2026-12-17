# Proposal

## Why

M2.4 (audit §§5.2 and 7, F01 and the F09 boundary): at `d8dc6bc` plus M2.1–M2.3, `./sitl` prepares images but operators must repeat Compose arguments and interpret health, logs and volume names themselves. F01 isolated the base projects, but matching a project name does not establish ownership, especially when automated tests and operators share an engine.

## What Changes

- Add `./sitl up|status|logs|stop|down|runs <profile>` with explicit selection on every invocation. Keep `--fleet` for internal ArduPilot, `--split` for JSBSim and `-p` for project overrides. Use the README example names, separating single Copter from fleet, unless overridden.
- Mark only CLI-created project resources. Refuse to take over direct Compose deployments, independent automation, foreign checkouts, mixed projects or unmarked retained volumes. Keep the CLI optional: no image, entrypoint or base Compose changes.
- Start only the selected local images without implicit builds, pulls or validation containers. Wait for autopilot health before showing connection instructions. Do not replace running workloads or automatically tear down a partial start.
- Show actual service state, health, published endpoints and bounded logs. Stop gracefully; `down` additionally removes verified project containers and their private network, never volumes.
- List retained named storage and known in-container paths from metadata alone, including after `down`. Do not claim to enumerate historical runs or reconstruct lost metadata.

## Capabilities

### New Capabilities

- `operator-deployment-lifecycle`: explicitly select, start, inspect and retire a CLI-owned deployment while preserving retained storage and independent automation.

### Modified Capabilities

None. Direct Compose project defaults, storage ownership, existing discovery, diagnostics, build, validation and runtime readiness contracts remain unchanged.

## Impact

Extend `sitl` and host helpers and tests under `scripts/`, with focused README, design, changelog and DOX updates. Cover `ardupilot` single and fleet, `px4-sih`, and combined and split `ardupilot-jsbsim` and `px4-jsbsim`. The new CLI writes ownership labels on new resources only. Selecting an existing direct project's name does not opt it in; use the original tools or a different project name.

No automatic adoption, global last-run selection, arbitrary Compose overlays, volume deletion, state migration, new resume semantics, run manifests or runtime changes. F09 historical records belong to M3. Implementation verification stays offline during the shared test. No real Docker actions, daemon or WSL changes are authorized by this plan.
