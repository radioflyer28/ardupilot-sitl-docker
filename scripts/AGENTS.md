# Scripts DOX


## Purpose

Owns host CLI commands, release builds and config bundle generation.


## Ownership

- `sitl_discovery.py`: shared profile and deployment catalog for `./sitl`.
  Keep help and `profiles` offline and independent of the working directory.
  For `images`, use base Compose renders without implicit `.env` and inspect
  only selected local references. Distinguish absence from failed checks.
- `sitl_doctor.py`: check environment and selected prerequisites. Separate
  required failures from build and client advisories. Never repair the host,
  restart services or modify containers, volumes, contexts or builders.
- `sitl_ports.py`: compare selected publications passively; no bind or network
  probes. Do not infer remote or Windows port availability from Linux sockets.
- `sitl_build.py`: prepare fixed local recipes only. Inspect before writes,
  gate derived autopilots on the exact verified base and recheck outputs.
  Never replace existing tags implicitly or inherit registry export settings.
- `sitl_validate.py`: run installed validators by ID, without network, ports,
  pulls or retained volumes. Only remove a verified owned validator. Split
  physics is presence-only. Never launch a simulation for validation.
- `sitl_project.py`: verify the entire selected project including stopped
  containers, network attachments and retained storage. Never infer ownership
  from Compose names or labels alone, or treat unknown resources as absent.
- `sitl_launch.py`: stage explicit services with a private overlay; verify
  ownership and local image IDs before any start. No pulls or recreation.
- `sitl_lifecycle.py`: manage only verified CLI resources. Keep direct Docker,
  Compose and SDK workflows independent of CLI metadata. Recheck ownership
  between mutations. Stop vehicles before physics and retire by full ID only;
  never remove volumes, orphans or unrelated networks.
- `test_*.py` and `lifecycle_fake.py`: exercise the executable
  with isolated PATHs and recording fakes. Run release wrappers in temporary
  checkouts. Never require a daemon, real build, container or socket listing.
- `build-release-image.sh` and `build-px4-sih-image.sh`: public release commands.
  Each owns its firmware ref, build targets, tags, archive stem and cache default.
- `image-build.sh`: sourced shared Buildx cache, compression and output handling.
  Keep `archive` (load and save), `local` (load only) and `registry` (push) consistent.
- `check-jsbsim-base.sh`: read-only local base and builder checks. Never
  bootstrap, build, pull or change context. Test with the recording Docker fake.
- `populate-config-bundles.py`: generates mountable SITL config bundles from
  the local ArduPilot checkout.


## Local Contracts

- Scripts should be runnable from the repository root.
- Generated catalogs default to ignored `configs/generated-frames/`.
- Release archives default to ignored `dist/images/`.
- Keep defaults conservative and document environment overrides in README.


## Work Guidance

- Shell scripts should use `set -euo pipefail`.
- Python scripts should use only standard-library dependencies unless there is
  a clear reason otherwise.
- Do not require network access in config-generation scripts.


## Verification

- Shell syntax:
  `for script in scripts/*.sh; do bash -n "$script"; done`
- Host commands: `python3 -m unittest discover -s scripts -p 'test_*.py'`
- Python syntax: `python3 -m py_compile sitl scripts/*.py`
- Generator smoke test:
  `scripts/populate-config-bundles.py --output /tmp/generated-frames-test`


## Child DOX Index

No child DOX files.
