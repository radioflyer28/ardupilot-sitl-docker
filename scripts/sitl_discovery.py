"""Host-side discovery of the repository's supported Compose deployments."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import NamedTuple


ROOT = Path(__file__).resolve().parents[1]
SIH_EXAMPLE = "px4-sih:sihsim-quadx-v1.16.0"


class Deployment(NamedTuple):
    layout: str
    file: str
    services: tuple[str, ...]


# Only operator choices live here. Compose owns image selection and storage.
PROFILES = {
    "ardupilot": ("ArduCopter with built-in dynamics", (
        Deployment("internal", "compose.sitl.yml", ("sitl-0", "sitl-1", "sitl-2")),
    )),
    "ardupilot-jsbsim": ("ArduCopter with JSBSim (experimental)", (
        Deployment("combined", "compose.jsbsim.yml", ("sitl",)),
        Deployment("split", "compose.jsbsim-split.yml", ("sitl", "physics")),
    )),
    "px4-sih": ("PX4 with built-in SIH dynamics", (
        Deployment("internal", "compose.px4-sih.yml", ("px4",)),
    )),
    "px4-jsbsim": ("PX4 with JSBSim (experimental)", (
        Deployment("combined", "compose.px4-jsbsim.yml", ("px4",)),
        Deployment("split", "compose.px4-jsbsim-split.yml", ("px4", "physics")),
    )),
}


def selection(profile, split=False, fleet=False):
    """Map a checked profile/layout request to the base file and active services."""
    deployment = next(d for d in PROFILES[profile][1] if (d.layout == "split") == split)
    services = deployment.services
    if profile == "ardupilot" and not fleet:
        services = services[:1]
    return deployment, services


def profiles():
    for name, (purpose, deployments) in PROFILES.items():
        print(f"{name:<19} {purpose}")
        for deployment in deployments:
            layout = "combined (default)" if deployment.layout == "combined" else deployment.layout
            services = ", ".join(deployment.services)
            if name == "ardupilot":
                services = f"single: {deployment.services[0]}; fleet: {services}"
            print(f"  {layout:<19} {deployment.file}  [{services}]")
    return 0


class Unavailable(RuntimeError):
    """A shared prerequisite failed; don't repeat this check for each row."""


def docker(*args):
    try:
        result = subprocess.run(["docker", *args], cwd=ROOT, text=True, errors="replace",
                                capture_output=True, timeout=5)
    except subprocess.TimeoutExpired as exc:
        raise Unavailable("Docker command timed out") from exc
    except OSError as exc:
        raise Unavailable(f"cannot run Docker CLI: {exc}") from exc
    if result.returncode:
        message = result.stderr.strip() or f"Docker exited {result.returncode}"
        if ("cannot connect to the docker daemon" in message.lower()
                or "failed to connect to the docker api" in message.lower()
                or "'compose' is not a docker command" in message.lower()
                or "unknown command: docker compose" in message.lower()):
            raise Unavailable(message)
        raise RuntimeError(message)
    return result.stdout.strip()


def render_deployment(deployment):
    raw = docker("compose", "--env-file", os.devnull, "-f", deployment.file, "config", "--format", "json")
    try:
        data = json.loads(raw)
        services = data["services"]
        if not isinstance(services, dict) or set(services) != set(deployment.services):
            raise RuntimeError("unexpected Compose service set")
        refs = {name: services[name]["image"] for name in deployment.services}
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("invalid Compose JSON or missing service image") from exc
    if not all(isinstance(ref, str) and ref.strip() and "\0" not in ref for ref in refs.values()):
        raise RuntimeError("invalid Compose image reference")
    return data


def service_images(deployment):
    services = render_deployment(deployment)["services"]
    return {name: services[name]["image"] for name in deployment.services}


def unconfigured(profile):
    return profile == "px4-sih" and not os.environ.get("PX4_SIH_IMAGE")


def inspect_image(ref, *, run=docker):
    try:
        image_id = run("image", "inspect", "--format", "{{.Id}}", "--", ref)
    except RuntimeError as exc:
        # Don't confuse an inaccessible engine with an absent local image.
        if re.fullmatch(r"(?:Error response from daemon: |Error: )?No such (?:image|object): "
                        + re.escape(ref), str(exc)):
            return None
        raise
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise RuntimeError("unrecognized local image ID")
    return image_id


def local_image(tag, *, run=docker):
    """Fresh inspection for actions that must stop if presence is unknown."""
    try:
        return inspect_image(tag, run=run)
    except RuntimeError as exc:
        issue = "timed out" if "timed out" in str(exc).lower() else "failed"
        raise RuntimeError(f"Inspection {issue} for {tag}: presence unknown. Check the engine and access.") from exc


class ImageInventory:
    """Inspect each reference once per report, including failed inspections."""

    def __init__(self):
        self.results = {}
        self.unavailable = False

    def lookup(self, ref):
        if ref not in self.results:
            if self.unavailable:
                return "unknown", None
            try:
                image_id = inspect_image(ref)
                self.results[ref] = ("present", image_id) if image_id else ("missing", None)
            except RuntimeError as exc:
                self.unavailable = isinstance(exc, Unavailable)
                self.results[ref] = ("unknown", None)
                raise
        return self.results[ref]


def images():
    try:
        context = docker("context", "show")
        if not context:
            raise RuntimeError("Docker returned an empty context")
    except RuntimeError as exc:
        print(f"Cannot determine Docker context: {exc}", file=sys.stderr)
        return 1
    print(f"Docker context: {context} (exported variables only; no implicit .env)")
    print("Local image presence does not verify compatibility or readiness.")
    inventory = ImageInventory()
    failed = False
    for name, (_, deployments) in PROFILES.items():
        for deployment in deployments:
            print(f"\n{name} / {deployment.layout}")
            if unconfigured(name):
                print("  px4: unconfigured (PX4_SIH_IMAGE)")
                print(f"  Example: export PX4_SIH_IMAGE={SIH_EXAMPLE}")
                continue
            try:
                refs = service_images(deployment)
            except RuntimeError as exc:
                print(f"  {deployment.file}: unknown")
                print(f"Cannot render Compose file {deployment.file}: {exc}", file=sys.stderr)
                if isinstance(exc, Unavailable):
                    return 1
                failed = True
                continue
            for service, ref in refs.items():
                try:
                    state, image_id = inventory.lookup(ref)
                except RuntimeError as exc:
                    print(f"Cannot inspect image {ref}: {exc}", file=sys.stderr)
                    state, image_id = "unknown", None
                    failed = True
                detail = f"  {image_id}" if image_id else ""
                print(f"  {service}: {ref}  {state}{detail}")
    return 1 if failed else 0
