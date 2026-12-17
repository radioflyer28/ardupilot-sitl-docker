"""Read-only checks for a workstation or a selected prebuilt deployment."""
import os
from pathlib import Path
import platform
import re
import shutil
import sys

from .sitl_discovery import (PROFILES, ROOT, SIH_EXAMPLE, ImageInventory, Unavailable,
                             docker, render_deployment, selection, unconfigured)
from .sitl_ports import check_ports


class Report:
    def __init__(self):
        self.failures = 0
        self.warnings = 0

    def passed(self, message):
        print(f"PASS  {message}")

    def skip(self, message):
        print(f"SKIP  {message}")

    def problem(self, message, *, required=True):
        if required:
            self.failures += 1
            print(f"FAIL  {message}", file=sys.stderr)
        else:
            self.warnings += 1
            print(f"WARN  {message}")

    def finish(self):
        print(f"Summary: {self.failures} failures, {self.warnings} warnings. Not a runtime health check.")
        return int(bool(self.failures))


def host(report):
    distro = os.getenv("WSL_DISTRO_NAME")
    wsl = bool(distro or os.getenv("WSL_INTEROP") or "microsoft" in platform.release().lower())
    try:
        system = distro or platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError):
        system = platform.system()
    report.passed(f"Host: {system}{' (WSL)' if wsl else ''}; Python {platform.python_version()}")
    return wsl


def reason(error):
    # Never echo arbitrary CLI diagnostics: they can contain endpoint credentials.
    message = str(error).lower()
    for known in ("timed out", "permission denied", "access denied"):
        if known in message:
            return known
    if isinstance(error, ValueError) or message.startswith(("invalid", "unexpected", "unrecognized")):
        return "invalid response"
    if isinstance(error, Unavailable) or "connection refused" in message or "connection failed" in message:
        return "connection unavailable"
    return "unavailable"


def engine(report, wsl):
    stage = "Docker context"
    try:
        context = docker("context", "show")
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+", context):
            raise ValueError
        stage = "Docker endpoint"
        override = os.getenv("DOCKER_HOST") if not os.getenv("DOCKER_CONTEXT") else None
        endpoint = override or docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        if not re.match(r"^[a-z]+://.+", endpoint):
            raise ValueError
        local = endpoint.startswith("unix:///")
        source = "DOCKER_HOST" if override else "DOCKER_CONTEXT" if os.getenv("DOCKER_CONTEXT") else "context"
        report.passed(f"Docker context: {context}; {source} selects {endpoint.partition(':')[0]} endpoint")
    except (RuntimeError, ValueError) as exc:
        report.problem(f"{stage}: {reason(exc)}. Check docker context show, DOCKER_CONTEXT and DOCKER_HOST.")
        report.skip("Docker server: no verified endpoint")
        return None

    try:
        version, system = docker("version", "--format", "{{.Server.Version}} {{.Server.Os}}").split()
        if not version[0].isdigit():
            raise ValueError
    except (RuntimeError, ValueError) as exc:
        hint = "Compare docker version and docker context show in this shell."
        if local:
            socket = Path(endpoint.removeprefix("unix://"))
            try:
                visible = socket.is_socket()
            except OSError:
                visible = False
            if not visible:
                hint += f" Selected socket not visible: {socket}."
            if wsl:
                hint += " Check Docker Desktop status and WSL Integration for this distribution."
        report.problem(f"Docker server: {reason(exc)}. {hint}")
        return None
    if system != "linux":
        report.problem("Docker server: Linux containers required. Check the intended engine and context.")
        return None
    report.passed(f"Docker server: {version} (Linux)")
    return context, local


def environment(report, wsl):
    try:
        client = docker("--version")
        # Distribution-specific build suffixes are not part of the client version.
        client = client.partition(",")[0]
        if not re.fullmatch(r"Docker version \d[\w.+~-]*", client):
            raise ValueError
    except (RuntimeError, ValueError) as exc:
        hint = "Check PATH and Docker Desktop's per-distro WSL Integration." if wsl else "Check Docker in PATH."
        issue = "not found" if not shutil.which("docker") else reason(exc)
        report.problem(f"Docker CLI: {issue}. {hint}")
        report.skip("Context, server and Compose require the Docker CLI")
        return None
    report.passed(f"Docker CLI: {client}")
    connection = engine(report, wsl)
    check_buildx(report, connection)
    stage = "Compose version"
    try:
        version = docker("compose", "version", "--short")
        if not re.fullmatch(r"v?\d[\w.+~-]*", version):
            raise ValueError
        stage = "Compose up help"
        help_text = docker("compose", "up", "--help")
    except (RuntimeError, ValueError) as exc:
        report.problem(f"{stage}: {reason(exc)}. Check docker compose version and up --help.")
        return None
    if not re.search(r"(?<!\S)--wait(?!\S)", help_text):
        report.problem(f"Compose {version}: up --wait not found. Check docker compose up --help.")
        return None
    report.passed(f"Compose: {version} supports up --wait")
    return connection


def local_builder(text, context):
    """Mirror check-jsbsim-base.sh, without requiring an image or bootstrapping."""
    fields = {}
    for line in text.splitlines():
        key, _, value = line.strip().partition(":")
        fields.setdefault(key, []).append(value.strip())
    name = fields.get("Name", [""])[0]
    drivers = fields.get("Driver", [])
    endpoints = fields.get("Endpoint", [])
    statuses = fields.get("Status", [])
    matches = bool(name and drivers == ["docker"] and endpoints == [context] and statuses == ["running"])
    # Do not print remote URLs, which may include credentials.
    def label(value):
        return value if re.fullmatch(r"[\w.+-]+", value) else "unknown"
    endpoint = label(endpoints[0]) if len(endpoints) == 1 else "multiple or unknown"
    summary = (f"{label(name)} (driver={label(drivers[0]) if drivers else 'unknown'}, "
               f"endpoint={endpoint}, status={label(statuses[0]) if statuses else 'unknown'})")
    return summary, matches


def check_buildx(report, connection):
    try:
        if not docker("buildx", "version"):
            raise ValueError
        report.passed("Buildx installed")
        if not connection:
            report.skip("Builder inspection requires the selected Linux engine")
            return
        summary, matches = local_builder(docker("buildx", "inspect"), connection[0])
    except (RuntimeError, ValueError) as exc:
        report.problem(f"Buildx: {reason(exc)}. Check buildx version and the selected builder before building.",
                       required=False)
        return
    if matches:
        report.passed(f"Builder {summary} matches the context for local bases")
    else:
        report.problem(f"Builder {summary}: cannot verify local base visibility. Check docker buildx inspect.",
                       required=False)


def storage_space(path):
    """Check the nearest existing host destination without writing a probe."""
    parent = path
    try:
        while not parent.exists() and parent != parent.parent and not parent.is_symlink():
            parent = parent.parent
        if not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK):
            raise OSError("not a writable directory")
        free = shutil.disk_usage(parent).free
        if not free:
            raise OSError("no space available")
    except OSError as exc:
        raise RuntimeError(f"Storage {path}: {exc}. Check host permissions and space at {parent}.") from exc
    return parent, free


def storage(report, path):
    try:
        parent, free = storage_space(path)
    except RuntimeError as exc:
        report.problem(str(exc), required=False)
        return
    report.passed(f"Storage {path}: {free:,} bytes available on host at {parent}")


def host_advice(report):
    for tool, purpose in (("zstd", "archive export and restore"), ("mavproxy.py", "optional MAVProxy client")):
        if shutil.which(tool):
            report.passed(f"{tool} available for {purpose}")
        else:
            report.problem(f"{tool} not found; check PATH for {purpose}.", required=False)
    cache = os.getenv("CACHE_DIR")
    paths = [cache] if cache else [".buildx-cache", ".buildx-cache/px4-sih"]
    for path in (*paths, os.getenv("OUTPUT_DIR") or "dist/images", "artifacts"):
        storage(report, ROOT / path)


def check_px4_inputs(report, config, local):
    if not local:
        report.problem("px4: cannot verify remote /configs bind. Check its source on the selected host.")
        return
    volumes = config.get("volumes")
    if not isinstance(volumes, list):
        report.problem("px4: check the required /configs bind in the Compose file.")
        return
    source = next((v.get("source") for v in volumes if isinstance(v, dict) and v.get("type") == "bind"
                   and v.get("target") == "/configs" and v.get("read_only") is True), None)
    try:
        if not isinstance(source, str) or not Path(source).is_absolute():
            raise ValueError
        root = Path(source).resolve(strict=True)
        if not root.is_dir() or not os.access(root, os.R_OK | os.X_OK):
            raise ValueError
    except (OSError, ValueError, RuntimeError):
        report.problem(f"px4: check readable, read-only /configs directory: {source or 'missing bind'}")
        return
    report.passed(f"px4: /configs from {root}")
    env = config.get("environment", {})
    if not isinstance(env, dict):
        report.problem("px4: check the rendered service environment.")
        return
    for key in ("MISSION_FILE", "FENCE_FILE", "RALLY_FILE"):
        value = env.get(key)
        if not value:
            continue
        try:
            relative = (Path("/configs") / value).relative_to("/configs")
            if ".." in relative.parts:
                raise ValueError
            path = (root / relative).resolve()
            if not path.is_relative_to(root) or not path.is_file() or not os.access(path, os.R_OK):
                raise ValueError
        except (OSError, ValueError, TypeError, RuntimeError):
            report.problem(f"px4 {key}: cannot verify {value!r}. Check for a readable file within {root}.")
        else:
            report.passed(f"px4 {key}: readable")
    return root


def check_deployments(report, profile, fleet, split, local, wsl):
    inventory = ImageInventory()
    for name, (_, deployments) in PROFILES.items():
        if profile and name != profile:
            continue
        if unconfigured(name):
            report.problem(f"{name}: unconfigured. Select PX4_SIH_IMAGE (example: {SIH_EXAMPLE}).",
                           required=bool(profile))
            continue
        layouts = [selection(profile, split, fleet)] if profile else [(d, d.services) for d in deployments]
        for deployment, selected in layouts:
            if profile == "ardupilot":
                env_file = ROOT / "env.list"
                try:
                    readable = env_file.is_file() and os.access(env_file, os.R_OK)
                except OSError:
                    readable = False
                if not readable:
                    report.problem(f"{', '.join(selected)}: check required readable file {env_file}.")
                    report.skip("Compose render requires env.list")
                    return
                report.passed(f"{env_file} readable")
            try:
                data = render_deployment(deployment)
                if not isinstance(data.get("name"), str) or not data["name"]:
                    raise RuntimeError("invalid project")
            except RuntimeError as exc:
                report.problem(f"Compose {deployment.file}: {reason(exc)}. Check its exported settings and inputs.",
                               required=bool(profile))
                if isinstance(exc, Unavailable):
                    return
                continue
            scope = f"{name}/{deployment.layout}"
            if profile:
                report.passed(f"Project {data['name']}: {', '.join(selected)}")
            images = {}
            for service in selected:
                config = data["services"][service]
                images.setdefault(config["image"], []).append(service)
                if profile and service == "px4":
                    check_px4_inputs(report, config, local)
            if profile:
                check_ports(report, [data["services"][s] for s in selected], local, wsl)
            for ref, services in images.items():
                label = f"{scope} {','.join(services)}: {ref}"
                hint = "Check image inspect permissions and the active engine."
                try:
                    state, _ = inventory.lookup(ref)
                except RuntimeError as exc:
                    state = "unknown"
                    hint = f"Inspection {reason(exc)}. {hint}"
                if state == "present":
                    report.passed(f"{label} present")
                else:
                    if state == "missing":
                        hint = "Check the exact local tag and selected context."
                    report.problem(f"{label} {state}. {hint}", required=bool(profile))


def doctor(profile, fleet, split):
    report = Report()
    scope = profile or "general environment"
    if profile == "ardupilot":
        scope += " / fleet" if fleet else " / single"
    elif profile and profile.endswith("-jsbsim"):
        scope += " / split" if split else " / combined"
    print(f"SITL doctor: {scope} (exported variables, no implicit .env)")
    wsl = host(report)
    host_advice(report)
    connection = environment(report, wsl)
    if not connection:
        report.skip("Deployment checks require a Linux engine and Compose with --wait")
    else:
        check_deployments(report, profile, fleet, split, connection[1], wsl)
    return report.finish()
