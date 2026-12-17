"""Check resolved Compose projects and mounts without starting containers."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sitl_discovery


PROJECTS = {
    "sitl": "sitl-ardupilot",
    "jsbsim": "sitl-ardupilot-jsbsim",
    "jsbsim-split": "sitl-ardupilot-jsbsim-split",
    "px4-sih": "sitl-px4-sih",
    "px4-jsbsim": "sitl-px4-jsbsim",
    "px4-jsbsim-split": "sitl-px4-jsbsim-split",
}


def render(profile, address, *, overlay=None, env_project=None, cli_project=None, model=None):
    env = dict(os.environ, PX4_SIH_IMAGE="px4-sih:config-only", SITL_BIND_ADDRESS=address,
               JSBSIM_MODELS_DIR="/tmp/config-only-models", JSBSIM_MODEL="HeavyQuad")
    env.pop("COMPOSE_PROJECT_NAME", None)
    env.pop("MODEL", None)
    env["PX4_SIM_MODEL"] = "sihsim_xvert"  # Must not leak into the container.
    if model is not None:
        env["MODEL"] = model
    if env_project:
        env["COMPOSE_PROJECT_NAME"] = env_project
    cmd = ["docker", "compose", "--env-file", os.devnull, "-f", f"compose.{profile}.yml"]
    if overlay:
        cmd.extend(["-f", overlay])
    if cli_project:
        cmd.extend(["-p", cli_project])
    return json.loads(subprocess.check_output(cmd + ["config", "--format", "json"], env=env))


def expected_mounts(profile):
    # (service, volume key, mount target, read-only)
    if profile == "sitl":
        return {(f"sitl-{i}", f"sitl-{i}-runs", "/home/ardupilot/runs", False) for i in range(3)}
    if profile == "px4-sih":
        return {("px4", "px4-runs", "/artifacts", False)}
    if profile.startswith("px4-"):
        vehicle, key, target = "px4", "px4-runs", "/home/px4/runs"
    else:
        vehicle, key, target = "sitl", "autopilot-runs", "/home/ardupilot/runs"
    mounts = {(vehicle, key, target, False)}
    if profile.endswith("-split"):
        mounts.add(("physics", "physics-runs", "/physics", False))
        mounts.add((vehicle, "physics-runs", "/physics", True))
    return mounts


def check_config(data, profile, project, address):
    services = data["services"]
    assert data["name"] == project, (profile, data["name"], project)
    expected = expected_mounts(profile)
    names = {key: volume["name"] for key, volume in data["volumes"].items()}
    assert names == {key: f"{project}_{key}" for _, key, _, _ in expected}, (profile, names)
    mounts = {(service, m["source"], m["target"], m.get("read_only", False))
              for service, config in services.items() for m in config.get("volumes", [])
              if m["type"] == "volume"}
    assert mounts == expected, (profile, mounts, expected)
    for service, _, target, _ in expected:
        if target == "/physics":
            continue
        variable = "PX4_RUN_DIR" if service == "px4" else "SITL_RUN_DIR"
        root = services[service]["environment"][variable]
        assert root == ("/artifacts/run" if profile == "px4-sih" else target), (profile, root)
    ports = [p for config in services.values() for p in config.get("ports", [])]
    assert ports and all(p["host_ip"] == address for p in ports), (profile, address, ports)


def check_px4_models():
    for profile in ("px4-sih", "px4-jsbsim", "px4-jsbsim-split"):
        for model in (None, "", "sihsim_airplane"):
            data = render(profile, "127.0.0.1", model=model)
            env = data["services"]["px4"]["environment"]
            expected = (model or "") if profile == "px4-sih" else "jsbsim_quadrotor_x"
            assert env.get("MODEL", "") == expected, (profile, model, env.get("MODEL"))
            assert "PX4_SIM_MODEL" not in env, (profile, model)


def check_discovery():
    """Compare the CLI resolver to independent Compose renders, without image inspection."""
    catalog = {d.file: d for _, deployments in sitl_discovery.PROFILES.values() for d in deployments}
    assert set(catalog) == {f"compose.{p}.yml" for p in PROJECTS}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for file in (*catalog, "env.list"):
            shutil.copyfile(ROOT / file, root / file)
        (root / ".env").write_text("ARDUPILOT_SITL_IMAGE=ignored:implicit\n"
                                   "PX4_SIH_IMAGE=ignored:implicit\n"
                                   "PX4_JSBSIM_PHYSICS_IMAGE=ignored:implicit\n")
        env = {"PATH": os.environ["PATH"], "HOME": os.environ["HOME"],
               "DOCKER_HOST": f"unix://{root}/no-daemon.sock", "PX4_SIH_IMAGE": "px4-sih:config-only"}
        with patch.object(sitl_discovery, "ROOT", root), patch.dict(os.environ, env, clear=True):
            for profile in PROJECTS:
                deployment = catalog[f"compose.{profile}.yml"]
                services = render(profile, "127.0.0.1")["services"]
                expected = {name: data["image"] for name, data in services.items()}
                assert sitl_discovery.service_images(deployment) == expected, deployment
            os.environ.update(PX4_SIH_IMAGE="lab/sih:trial", PX4_JSBSIM_PHYSICS_IMAGE="lab/physics:trial")
            assert sitl_discovery.service_images(catalog["compose.px4-sih.yml"])["px4"] == "lab/sih:trial"
            split = sitl_discovery.service_images(catalog["compose.px4-jsbsim-split.yml"])
            assert split["physics"] == "lab/physics:trial"
    print("Discovery: six layouts, exported image overrides and ignored implicit .env OK")

def main():
    check_discovery()
    check_px4_models()
    for address in ("127.0.0.1", "0.0.0.0"):
        defaults = {p: render(p, address) for p in PROJECTS}
        projects = {data["name"] for data in defaults.values()}
        volumes = {v["name"] for data in defaults.values() for v in data["volumes"].values()}
        assert (len(projects), len(volumes)) == (6, 10), (projects, volumes)
        for profile, project in PROJECTS.items():
            check_config(defaults[profile], profile, project, address)
            overlay = None
            if profile == "sitl":
                overlay = "docker/compose.qualification.yml"
            elif "jsbsim" in profile:
                overlay = f"compose.{profile}-models.yml"
            if overlay:
                check_config(render(profile, address, overlay=overlay), profile, project, address)
            for cli_project in (None, "legacy"):
                data = render(profile, address, env_project="second", cli_project=cli_project)
                check_config(data, profile, cli_project or "second", address)
        print(f"{address}: {len(projects)} default projects, {len(volumes)} run volumes; overlays and overrides OK")


if __name__ == "__main__":
    main()
