# Design

## Context

`docker/sitl_config.py` resolves the ArduPilot input list, then `run-sitl.py` resolves the host, writes `tmp/jsbsim.parm`, appends it and persists configuration. `px4_supervisor.py` prints validation JSON while `px4_jsbsim_runtime.py` writes its launch record only after a simulator handshake.

## Goals / Non-Goals

**Goals:** Make the two phases comparable without changing what runs. **Non-goals:** read back firmware state, create requested/resolved files, change archive policy or add a new reporting command.

## Decisions

For JSBSim only, add a `resolution` object with `phase` (`preview` or `launch`), `generated` descriptors and a `deferred` list of field names. Keep the existing ArduPilot version, `params` list and PX4 `physics`, `parameters` and `physics_instance` fields where currently present. Use empty deferred lists after resolution. Do not dump environment variables.

Represent ArduPilot's fixed final layer once as ordered settings shared by preview and file serialization. Describe its destination and final precedence without claiming the file exists at preview. Mark the launch `model` address as deferred until the existing host resolution. Append the real path only during staging; compare serialized input, launcher arguments and persisted JSON.

On PX4, name the geometry-dependent layer and defer `parameters` and `physics_instance` until `PhysicsSession` obtains them. Reuse its existing parameter mapping for both the written script and launch record. Preserve `--validate` as the PX4 interface and the compatibility ArduPilot resolver's delegation.

## Risks / Trade-offs

Strict consumers may reject extra keys. Document the additive object, advise ignoring unknown keys and test previous fields. Keep internal dynamics output unchanged. Rollback uses earlier helpers or images without transforming run data; consumers must allow older records without `resolution`.
