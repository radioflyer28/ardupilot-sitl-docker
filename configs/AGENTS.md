# Config Bundles DOX


## Purpose

Owns checked-in SITL config bundle examples and rules for generated frame
catalogs.


## Ownership

- `configs/frames/`: small checked-in examples only.
- `configs/examples/`: small copyable runtime config examples that are not
  full frame bundles.
- `configs/generated-frames/`: ignored output from
  `scripts/populate-config-bundles.py`.
- `configs/README.md`: the checked-in bundle index and generation instructions.
  The generator writes `MANIFEST.md` only in its selected output directory.


## Local Contracts

- Each checked-in bundle must be directly mountable as `SITL_CONFIG_DIR`.
- Frame bundles must include a local `vehicleinfo.json`; standalone runtime
  examples under `examples/` use stock frame metadata and need not include it.
- Relative paths inside bundle `vehicleinfo.json` should point to files in the
  same bundle directory.
- Runtime examples and bundles may use `scripts/` for Lua, `missions/` for QGC
  WPL 110 mission files, `fences/` for geofence JSON, and `rally/` for rally
  point JSON.
- Mission examples use MAVLink preload and must not require Lua enablement.
  Initial-state Lua examples still require their scripting/AHRS parameters.
- Do not check in full generated catalogs unless the user explicitly asks.


## Work Guidance

- Keep examples minimal and copyable.
- Runtime examples may include helper params or scripts when that makes the
  example runnable without changing stock frame bundles.
- Prefer refreshing examples from `./ardupilot/Tools/autotest` rather than
  hand-inventing parameter files.
- If adding a generated catalog for local use, use ignored
  `configs/generated-frames/`.


## Verification

- Validate edited bundle JSON with `python3 -m json.tool <path>`.
- For checked-in examples, validate:
  - `configs/frames/arducopter-quad/vehicleinfo.json`
  - `configs/frames/arduplane-plane/vehicleinfo.json`
- Validate checked-in plan artifact JSON with `python3 -m json.tool`.
- When changing generation behavior, run `scripts/populate-config-bundles.py`
  with `--output` pointed at a temporary directory.


## Child DOX Index

No child DOX files.
