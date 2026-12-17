"""Build only the documented local images. Compose overrides never become write targets."""
from dataclasses import dataclass
import os
import shutil
import subprocess

from .sitl_discovery import ROOT, SIH_EXAMPLE, docker, local_image
from .sitl_doctor import local_builder, reason, storage_space


@dataclass(frozen=True)
class Recipe:
    variable: str
    tag: str
    dockerfile: str
    target: str = ""
    release: tuple[str, ...] = ()


RELEASES = {
    "ardupilot": Recipe("ARDUPILOT_SITL_IMAGE", "ardupilot-sitl:copter-4.6.3", "Dockerfile",
                        release=("scripts/build-release-image.sh", "copter", "4.6.3")),
    "px4-sih": Recipe("PX4_SIH_IMAGE", SIH_EXAMPLE, "Dockerfile.px4-sih",
                      release=("scripts/build-px4-sih-image.sh", "sihsim_quadx", "v1.16.0")),
}
# Only the combined and autopilot stages depend on a local firmware image.
BASES = {"ardupilot-jsbsim": ("ardupilot", "ARDUPILOT_IMAGE"), "px4-jsbsim": ("px4-sih", "PX4_IMAGE")}


def recipes(profile, deployment):
    if profile in RELEASES:
        return (RELEASES[profile],)
    split = deployment.layout == "split"
    target = "autopilot" if split else "combined"
    suffix = "split" if split else "local"
    if profile == "ardupilot-jsbsim":
        file = "Dockerfile.jsbsim"
        auto = Recipe("ARDUCOPTER_JSBSIM_IMAGE", f"ardupilot-sitl:qualify-4.6.3-jsbsim-{suffix}", file, target)
        simulator = Recipe("JSBSIM_IMAGE", "jsbsim:qualify-1.3.3-split", file, "simulator")
    else:
        file = "Dockerfile.px4-jsbsim"
        auto = Recipe("PX4_JSBSIM_IMAGE", f"px4-jsbsim:qualify-v1.16.0-{suffix}", file, target)
        simulator = Recipe("PX4_JSBSIM_PHYSICS_IMAGE", "px4-jsbsim:qualify-v1.16.0-physics", file, "simulator")
    return (auto, simulator) if split else (auto,)


def check_tools(*tools):
    for tool in tools:
        if not shutil.which(tool):
            raise RuntimeError(f"Build requires {tool} in PATH")


def check_buildx(context, needs_base):
    try:
        if not docker("buildx", "version"):
            raise ValueError
        if needs_base:
            summary, matches = local_builder(docker("buildx", "inspect"), context)
    except (RuntimeError, ValueError) as exc:
        raise RuntimeError(f"Buildx check: {reason(exc)}. Check docker buildx version and inspect.") from exc
    if needs_base and not matches:
        raise RuntimeError(f"Cannot verify builder {summary} shares the local store for context {context}.")


def release_command(recipe):
    check_tools("bash", "dirname", "tr", "mkdir")
    cache = ".buildx-cache/px4-sih" if recipe == RELEASES["px4-sih"] else ".buildx-cache"
    storage_space(ROOT / (os.getenv("CACHE_DIR") or cache))
    storage_space(ROOT / "dist/images")  # image-build.sh creates this even for local loads.
    env = os.environ.copy()
    # Keep Docker connectivity, cache and job settings, not alternate release recipes.
    for key in ("IMAGE_REPO", "OUTPUT_DIR", "DOCKERFILE", "BASE_IMAGE", "TAG", "ZSTD_LEVEL", "PX4_BUILDER_IMAGE",
                "RUNTIME_BASE_IMAGE", "RUNTIME_TAG", "PX4_REPO", "PX4_CLONE_DEPTH", "PX4_SUBMODULE_PATHS",
                "PX4_BUILD_TARGET", "PX4_BUILD_DIR"):
        env.pop(key, None)
    env["IMAGE_OUTPUT"] = "local"
    return recipe.release, env


def ensure_base(profile, with_base):
    base_profile, argument = BASES[profile]
    base = RELEASES[base_profile]
    check_tools("bash")
    print(f"Firmware base: {base.tag}", flush=True)
    if not local_image(base.tag):
        if not with_base:
            raise RuntimeError(f"Missing {base.tag}. Run ./sitl build {base_profile} or retry with --with-base.")
        produce(base, *release_command(base))
    try:
        subprocess.run(["scripts/check-jsbsim-base.sh", profile, base.tag], cwd=ROOT, check=True, timeout=30)
    except (subprocess.SubprocessError, OSError) as exc:
        raise RuntimeError(f"Local base preflight failed for {base.tag}; check the builder and image.") from exc
    return ["--build-arg", f"{argument}={base.tag}"]


def reused(tag, image_id):
    print(f"Reused {tag}  {image_id} (freshness not checked)", flush=True)


def produce(recipe, command, env=None, *, replace=False):
    # Recheck after potentially slow prerequisites. Do not use cached pre-build results.
    if not replace and (image_id := local_image(recipe.tag)):
        reused(recipe.tag, image_id)
        return
    print(f"Building local output {recipe.tag}", flush=True)
    try:
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Build failed for {recipe.tag}: {exc}") from exc
    image_id = local_image(recipe.tag)
    if not image_id:
        raise RuntimeError(f"Build finished but {recipe.tag} is missing from the selected engine.")
    print(f"Built {recipe.tag}  {image_id}", flush=True)


def build(profile, deployment, context, with_base, rebuild):
    outputs = recipes(profile, deployment)
    for recipe in outputs:
        if os.getenv(recipe.variable) not in (None, "", recipe.tag):
            raise RuntimeError(f"{recipe.variable} conflicts with {recipe.tag}. Unset it or use a manual build.")
    pending = []
    for recipe in outputs:
        image_id = local_image(recipe.tag)
        if image_id and not rebuild:
            reused(recipe.tag, image_id)
        else:
            print(f"{'Rebuild' if image_id else 'Build'}: {recipe.tag}", flush=True)
            pending.append(recipe)
    if pending:
        check_buildx(context, any(r.target in ("combined", "autopilot") for r in pending))
    for recipe in pending:
        if recipe.release:
            produce(recipe, *release_command(recipe), replace=rebuild)
        else:
            extra = [] if recipe.target == "simulator" else ensure_base(profile, with_base)
            command = ["docker", "buildx", "build", "--target", recipe.target, "--load", "-f", recipe.dockerfile,
                       *extra, "-t", recipe.tag, "."]
            produce(recipe, command, replace=rebuild)
    if profile == "px4-sih":
        print(f"export PX4_SIH_IMAGE={SIH_EXAMPLE}")
    print(f"./sitl validate {profile}" + (" --split" if deployment.layout == "split" else ""))
