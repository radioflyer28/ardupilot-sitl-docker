# Scripts DOX


## Purpose

Owns repository helper scripts for release builds and config bundle generation.


## Ownership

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
- Python syntax:
  `python3 -m py_compile scripts/populate-config-bundles.py`
- Generator smoke test:
  `scripts/populate-config-bundles.py --output /tmp/generated-frames-test`


## Child DOX Index

No child DOX files.
