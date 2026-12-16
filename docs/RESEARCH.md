# Research index

Use these notes for background and sources. For current behavior see
[Design](DESIGN.md); for proposed work see the [backlog](FUTURE_WORK.md).

## Runtime configuration

| Question | Where to look |
| --- | --- |
| How does ArduPilot initialize a simulated vehicle? | [Initial state](INITIAL_STATE.md) covers the internal-physics Lua example and limits of pose injection. Generated initial-state configuration remains proposed. |
| Which inputs are uploaded at startup? | [Plan artifacts](PLAN_ARTIFACTS.md) distinguishes mission, fence and rally formats. [Examples](../configs/README.md) show the implemented per-vehicle inputs; fleet generation is planned. |
| Which PX4 settings depend on the release? | [PX4 SIH](PX4_SIH.md) covers build targets, native runtime settings and networking. |

## Dynamics and deployment

- [External simulator catalog](EXTERNAL_SIMULATORS.md): upstream support and
  backend selection. A catalog entry is not an installed integration.
- [Runtime profiles](RUNTIME_PROFILES.md): internal vs external dynamics,
  process placement, clock ownership, reset and proposed qualification experiments.
- [ArduCopter + JSBSim](ARDUCOPTER_JSBSIM.md) and [PX4 + JSBSim](PX4_JSBSIM.md):
  the two experimental integrations share model catalogs, not transport protocols.
  Both offer combined and split deployments.

## Runtime analysis logs

ArduPilot's filesystem logger writes `.BIN` files in `work/logs/`; use
`LOG_DISARMED=1` to include pre-arm activity. MAVProxy or another ground station
writes `.tlog` telemetry. `--aircraft` selects the MAVProxy directory; direct
TCP mode needs an external logger for telemetry. See [state and artifact
ownership](DESIGN.md#state-and-artifact-ownership) and the
[host directory example](../README.md#configure-a-run-and-keep-its-files).

## Qualification evidence

[Runtime qualification](RUNTIME_QUALIFICATION.md) records the exact images,
commands, results and limits for mounted helpers, installed images, Compose and
host clients. See the [ArduCopter](RUNTIME_QUALIFICATION.md#arducopterjsbsim-f450-qualification)
and [PX4](RUNTIME_QUALIFICATION.md#px4jsbsim-qualification) JSBSim checks before
extrapolating to other releases, deployments or models. Host tests alone do not
qualify firmware or aircraft fidelity.
