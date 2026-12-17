"""Check installed autopilot configuration without starting a Compose project."""
import csv
from io import StringIO
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import uuid

from .sitl_discovery import ROOT, SIH_EXAMPLE, docker, local_image, render_deployment, unconfigured
from .sitl_doctor import Report, check_px4_inputs, reason


OWNER_FORMAT = '{{.Id}} {{index .Config.Labels "sitl.validation"}}'


def validator_options(service, config, local):
    # Compose has already merged env.list, interpolation and per-service settings.
    # Never use bare --env KEY: that would copy an unrelated host value.
    env = config.get("environment")
    if not isinstance(env, dict) or not {"INSTANCE", "SYSID"} <= env.keys():
        raise RuntimeError(f"{service}: missing rendered service environment")
    if config.get("command") is not None or config.get("entrypoint") is not None:
        raise RuntimeError(f"{service}: unsupported Compose command or entrypoint override")
    options = []
    for key, value in sorted(env.items()):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) or not isinstance(value, str) or "\0" in value:
            raise RuntimeError(f"{service}: invalid rendered environment entry {key!r}")
        options.extend(["--env", f"{key}={value}"])

    volumes = config.get("volumes", [])
    if not isinstance(volumes, list) or any(not isinstance(v, dict) or v.get("type") not in ("bind", "volume")
                                            for v in volumes):
        raise RuntimeError(f"{service}: unsupported Compose mounts")
    binds = [v for v in volumes if v["type"] == "bind"]
    if service == "px4":
        if len(binds) != 1 or env.get("SITL_CONFIG_DIR") != "/configs":
            raise RuntimeError("px4: expected only the read-only /configs bind")
        report = Report()
        root = check_px4_inputs(report, config, local)
        if report.failures or not root:
            raise RuntimeError("px4: cannot verify required configuration inputs")
        # Docker parses --mount as CSV. Unlike -v, a missing source is an error.
        mount = StringIO()
        csv.writer(mount, lineterminator="\n").writerow(["type=bind", f"src={root}", "dst=/configs", "readonly"])
        options.extend(["--mount", mount.getvalue().removesuffix("\n")])
    elif binds:
        raise RuntimeError(f"{service}: unexpected bind mount in base deployment")
    return options


def container_present(cid, owner):
    try:
        identity = docker("container", "inspect", "--format", OWNER_FORMAT, cid)
    except RuntimeError as exc:
        if re.fullmatch(r"(?:Error response from daemon: |Error: )?No such (?:container|object): " + cid, str(exc)):
            return False
        raise RuntimeError("cannot confirm removal") from exc
    if identity != f"{cid} {owner}":
        raise RuntimeError("cannot confirm container ownership")
    return True


def cleanup(cidfile, owner):
    # A failed or interrupted Docker client is not proof of container removal.
    cid = cidfile.read_text().strip() if cidfile.is_file() else ""
    if not re.fullmatch(r"[a-f0-9]{64}", cid):
        raise RuntimeError("no confirmed container ID")
    if not container_present(cid, owner):
        return
    try:
        docker("container", "rm", "-f", cid)
    except RuntimeError:
        # --rm may have won the race. Only a confirmed absence is success.
        pass
    if container_present(cid, owner):
        raise RuntimeError(f"container {cid} still present")


def run_validator(image_id, options):
    owner = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="sitl-validate-") as tmp:
        cidfile = Path(tmp) / "id"
        command = ["docker", "run", "--rm", "--pull=never", "--network=none", "--no-healthcheck",
                   "--cidfile", str(cidfile), "--label", f"sitl.validation={owner}", *options, image_id, "--validate"]
        error = None
        # Give termination the same bounded cleanup path as a keyboard interrupt.
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, errors="replace", timeout=30)
            if result.returncode:
                error = (result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}")
        except subprocess.TimeoutExpired:
            error = "validator timed out"
        except KeyboardInterrupt:
            error = "validator interrupted"
        except OSError as exc:
            error = f"cannot run Docker: {exc}"
        finally:
            signal.signal(signal.SIGTERM, previous)
        try:
            cleanup(cidfile, owner)
        except (RuntimeError, OSError, ValueError) as exc:
            detail = f"{error}; " if error else ""
            raise RuntimeError(f"{detail}cleanup unconfirmed: {exc}. Inspect label sitl.validation={owner}.") from exc
        if error:
            raise RuntimeError(error)
        return result.stdout.strip()


def check_output(service, output, layout):
    if service == "px4":
        try:
            data = json.loads(output)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("family") == "px4" and "physics" in data:
            sysid, physics = data.get("sysid"), data["physics"]
            if type(sysid) is int and 1 <= sysid <= 255:
                if layout == "internal" and physics is None:
                    return
                expected = {"combined": "local", "split": "external"}.get(layout)
                if expected and isinstance(physics, dict) and physics.get("deployment") == expected:
                    return
    elif output == "run-sitl: configuration valid":
        return
    raise RuntimeError("unexpected installed --validate response; check the selected image")


def validate(profile, deployment, services, local):
    if unconfigured(profile):
        raise RuntimeError(f"Select PX4_SIH_IMAGE first (example: export PX4_SIH_IMAGE={SIH_EXAMPLE}).")
    if profile == "ardupilot" and not ((ROOT / "env.list").is_file() and os.access(ROOT / "env.list", os.R_OK)):
        raise RuntimeError("check the required env.list file")
    try:
        data = render_deployment(deployment)
        if not isinstance(data.get("name"), str) or not data["name"]:
            raise ValueError
    except (RuntimeError, ValueError) as exc:
        raise RuntimeError(f"Compose {deployment.file}: {reason(exc)}. Check exported settings and inputs.") from exc

    # Finish the entire selection's preflight before executing any image.
    images = {}
    checks = []
    for service in services:
        config = data["services"][service]
        tag = config["image"]
        if tag not in images:
            images[tag] = local_image(tag)
        if not images[tag]:
            raise RuntimeError(f"{service}: missing local image {tag}. Build or load it first.")
        if service == "physics":
            print(f"{service}: {tag} present (image presence only; simulator not validated)")
        else:
            checks.append((service, tag, validator_options(service, config, local)))

    for index, (service, tag, options) in enumerate(checks):
        print(f"Validating {service}: {tag} ({images[tag]})", flush=True)
        try:
            output = run_validator(images[tag], options)
            check_output(service, output, deployment.layout)
        except (OSError, RuntimeError) as exc:
            remaining = ", ".join(name for name, _, _ in checks[index + 1:])
            skipped = f"; not checked: {remaining}" if remaining else ""
            raise RuntimeError(f"{service} ({tag}) validation failed: {exc}{skipped}") from exc
        print(output)
    print("Configuration checks passed. Runtime health and flight behavior not tested.")
