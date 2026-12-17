# Proposal

## Why

M2.2 (audit §§5.3 and 7, following F05): the working tree at `d8dc6bc` plus M2.1 lists profiles and images, but operators must still distinguish a missing Docker client, an unreachable engine, a wrong context, a missing image and a build-only problem by hand. On a shared WSL workstation, troubleshooting must not interrupt another operator's long-running containers.

## What Changes

- Add `./sitl doctor` for a read-only Linux/WSL environment report with next steps and a summary of required failures versus warnings.
- Add `./sitl doctor <profile>` for the four M2.1 profiles, defaulting to one internal ArduCopter or combined JSBSim where applicable. Support explicit `--fleet` for internal ArduPilot and `--split` for either JSBSim profile.
- Check only the selected deployment's required images and host inputs in targeted mode. Report possible conflicts for its published ports from passive evidence only. Distinguish a local check from evidence about Windows or a remote engine.
- Keep build-only, optional client and storage advisories nonblocking. Provide focused Windows/WSL troubleshooting guidance without automatic repairs or restart instructions.

## Capabilities

### New Capabilities

- `operator-diagnostics`: diagnose host and selected deployment prerequisites and report what an operator can check next without disturbing active workloads.

### Modified Capabilities

None. Preserve discovery, Compose, runtime validation and build preflight behavior. In particular, `images` remains an inventory rather than a readiness test.

## Impact

Extends the host `sitl` command, shared discovery helpers under `scripts/`, host tests, README and existing design, changelog and DOX guidance. Reuses the uncommitted M2.1 baseline. No dependencies beyond existing host tools and the Python standard library.

No Docker Desktop, daemon or WSL restarts; no context or settings changes, port probes, container lifecycle actions, builds, pulls, installation, volume access or cleanup. No run-state migration, image capability certification, custom overlays, firmware validation or build orchestration. Those checks that need a live vehicle are not part of doctor.
