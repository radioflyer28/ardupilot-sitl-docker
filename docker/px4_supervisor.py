"""Initialize, supervise and monitor one prebuilt PX4 vehicle."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

from run_state import RunDirectory, enable_subreaper, healthcheck, inside_run_root, stop_groups
from runtime_capabilities import require_jsbsim


def px4_initializer(args):
    """Validate selected plans before claiming a run root or starting firmware."""
    helpers = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("px4_plan_upload", helpers / "upload-plan-artifacts.py")
    uploader = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = uploader
    spec.loader.exec_module(uploader)
    instance = int(os.environ.get("INSTANCE") or "0")
    if not 0 <= instance <= 254:
        raise ValueError("INSTANCE must be between 0 and 254")
    sysid = (args.target_system if args.target_system is not None else
             int(os.environ.get("PX4_PARAM_MAV_SYS_ID") or os.environ.get("SYSID") or instance + 1))
    if not 1 <= sysid <= 255:
        raise ValueError("target system must be between 1 and 255")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("initialization timeout must be finite and positive")
    config_dir = Path(os.environ.get("SITL_CONFIG_DIR") or "/configs").resolve()
    if inside_run_root(config_dir, args.root):
        raise ValueError(f"SITL_CONFIG_DIR must be outside the owned run directory: {config_dir}")
    selected = SimpleNamespace(config_dir=config_dir)
    for label in ("mission", "fence", "rally"):
        key = label.upper() + "_FILE"
        source = os.environ.get(key)
        path = uploader.resolve_path(source, config_dir).resolve() if source else None
        if path and inside_run_root(path, args.root):
            raise ValueError(f"{key} must be outside the owned run directory: {path}")
        setattr(selected, label, path)
    plans = uploader.selected_plans(selected)
    master = args.master or f"udpin:127.0.0.1:{31000 + instance}"
    command = [sys.executable, str(helpers / "upload-plan-artifacts.py"),
               "--master", master, "--target-system", str(sysid), "--target-component", "1",
               "--autopilot", "px4", "--timeout", str(args.timeout), "--wait-ready",
               "--config-dir", str(config_dir)]
    for label, path, _items in plans:
        command.extend(["--" + label, str(path)])
    return command, sysid


def main():
    """Supervise PX4 and advertise readiness only after MAVLink initialization."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--state", choices=("fresh", "resume"), default="fresh")
    parser.add_argument("--stop-timeout", type=float, default=10)
    parser.add_argument("--timeout", type=float, default=os.environ.get("PLAN_UPLOAD_TIMEOUT") or "60")
    parser.add_argument("--master", default=os.environ.get("PLAN_UPLOAD_MASTER"))
    parser.add_argument("--target-system", type=int)
    parser.add_argument("--healthcheck", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.healthcheck:
        return 0 if healthcheck(args.root) else 1
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or not 0 < args.stop_timeout <= 300:
        parser.error("command and stop timeout in (0, 300] required")
    requested = 0
    result = 1

    def stop(signum, _frame):
        nonlocal requested
        requested = signum

    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        initialize, sysid = px4_initializer(args)
        relay_enabled = os.environ.get("PX4_GCS_RELAY") or "0"
        if relay_enabled not in ("0", "1"):
            raise ValueError("PX4_GCS_RELAY must be 0 or 1")
        physics_config = None
        backend = os.environ.get("DYNAMICS_BACKEND") or "internal"
        if backend not in ("internal", "jsbsim"):
            raise ValueError("PX4 DYNAMICS_BACKEND must be internal or jsbsim")
        if backend == "jsbsim":
            require_jsbsim("PX4", os.environ)
            try:
                from px4_jsbsim_runtime import resolve, resolution, PhysicsSession
            except ImportError as exc:
                raise ValueError(f"Broken PX4 JSBSim installation; check integration dependencies: {exc}") from exc
            physics_config = resolve(args, sysid)
        if args.validate:
            report = {"family": "px4", "sysid": sysid, "physics": physics_config}
            if physics_config:
                report["resolution"] = resolution(args.root)
            print(json.dumps(report, indent=2))
            return 0
        enable_subreaper()
        with RunDirectory(Path(args.root).resolve(), args.state) as directory:
            processes = []
            try:
                directory.status("starting", sysid=sysid)
                relay = None
                relay_ready = directory.root / "tmp/gcs-relay.json"
                if relay_enabled == "1":
                    instance = int(os.environ.get("INSTANCE") or "0")
                    relay = subprocess.Popen([
                        sys.executable, str(Path(__file__).with_name("px4-gcs-relay.py")),
                        "--listen-port", str(18670 + instance), "--native-port", str(18570 + instance),
                        "--ready-file", str(relay_ready)], start_new_session=True)
                    processes.append(relay)
                physics = PhysicsSession(physics_config, directory, processes) if physics_config else None
                child_env = physics.prepare(lambda: requested) if physics else None
                child = subprocess.Popen(command, cwd=directory.work, env=child_env, start_new_session=True)
                processes.append(child)
                initializer = subprocess.Popen(initialize, start_new_session=True)
                processes.append(initializer)
                deadline = time.monotonic() + args.timeout
                ready = False
                while not requested:
                    if child.poll() is not None:
                        result = child.returncode or 1
                        raise RuntimeError(f"PX4 exited with status {child.returncode}")
                    if relay is not None and relay.poll() is not None:
                        raise RuntimeError(f"PX4 GCS relay exited with status {relay.returncode}")
                    initialized = initializer.poll()
                    if initialized is not None and initialized != 0:
                        raise RuntimeError(f"PX4 initialization failed with status {initialized}")
                    physics_ready = physics.ready() if physics else True
                    if ready and not physics_ready:
                        raise RuntimeError("PX4 JSBSim stopped reporting advancing physics")
                    if not ready and initialized == 0 and physics_ready and (relay is None or relay_ready.is_file()):
                        ready = True
                        print(f"run-px4: ready; SYSID={sysid}; run directory={directory.root}", flush=True)
                    if not ready and time.monotonic() > deadline:
                        raise RuntimeError("PX4 initialization timed out")
                    directory.status("ready" if ready else "initializing", sysid=sysid)
                    time.sleep(0.2)
                directory.status("stopping")
                return 128 + requested
            except Exception as exc:
                directory.status("failed", error=str(exc), code=result)
                raise
            finally:
                stop_groups(processes, args.stop_timeout)
                if requested:
                    directory.status("stopped")
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        print(f"run-px4: {exc}", file=sys.stderr)
        return result if result >= 0 else 128 - result
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
