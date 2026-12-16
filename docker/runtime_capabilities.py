"""Preflight deployment requirements without importing optional physics code."""
from pathlib import Path


HELPERS = Path(__file__).resolve().parent


def jsbsim_deployment(env):
    deployment = env.get("JSBSIM_DEPLOYMENT") or "local"
    if deployment not in ("local", "external"):
        raise ValueError("JSBSIM_DEPLOYMENT must be local or external")
    return deployment


def require_jsbsim(family, env):
    deployment = jsbsim_deployment(env)
    local = deployment == "local"
    if family == "PX4":
        required = ["px4_jsbsim_runtime.py", "jsbsim_adapter.py", "px4-rc.simulator"]
        if local:
            required.append("px4_jsbsim_adapter.py")
    else:
        # ArduCopter's external mode sends JSON directly to the simulator.
        required = ["jsbsim_adapter.py"] if local else []
    missing = [name for name in required if not (HELPERS / name).is_file()]
    if missing:
        target = "combined" if local else "autopilot"
        raise ValueError(f"{family} JSBSim {deployment} support is unavailable "
                         f"(missing {', '.join(missing)}); use the {target} JSBSim image")
    return deployment
