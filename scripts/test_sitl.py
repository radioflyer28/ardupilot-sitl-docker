"""Exercise the operator entrypoint without access to a real Docker engine."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "sitl"


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        (self.work / "python3").symlink_to(sys.executable)
        self.log = self.work / "calls"
        self.docker = self.work / "docker"
        self.docker.write_text('#!/bin/sh\necho "$@" >> "$LOG"\nexit 99\n')
        self.docker.chmod(0o755)

    def invoke(self, *args, cwd=None, code=0, **env):
        self.log.unlink(missing_ok=True)
        result = subprocess.run([CLI, *args], cwd=cwd or self.work, text=True,
                                env={"PATH": str(self.work), "LOG": str(self.log), **env},
                                capture_output=True, timeout=15)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result


class OfflineTests(CommandTests):
    def test_help_and_usage_do_not_invoke_docker(self):
        for cwd in (ROOT, self.work):
            help_text = self.invoke("--help", cwd=cwd).stdout
            self.assertFalse(self.log.exists())
            for name in ("profiles", "images"):
                self.assertIn(name, help_text)
                self.invoke(name, "--help", cwd=cwd)
                self.assertFalse(self.log.exists())
            self.invoke("profiles", cwd=cwd)
            self.assertFalse(self.log.exists())
            for args in ((), ("up",), ("profiles", "extra"), ("images", "--build")):
                with self.subTest(args=args):
                    self.assertIn("usage:", self.invoke(*args, cwd=cwd, code=2).stderr)
                    self.assertFalse(self.log.exists())

    def test_inventory_help(self):
        self.docker.unlink()
        help_text = self.invoke("images", "--help").stdout
        for token in ("export PX4_SIH_IMAGE=px4-sih:sihsim-quadx-v1.16.0", ".env",
                      "present", "missing", "unconfigured", "unknown", "Exit 0", "Exit 1", "Exit 2"):
            self.assertIn(token, help_text)

    def test_profiles_without_docker(self):
        self.docker.unlink()
        self.invoke("--help")
        listing = self.invoke("profiles").stdout
        self.assertEqual(listing, self.invoke("profiles", cwd=ROOT).stdout)
        headers = [line.split()[0] for line in listing.splitlines() if line and not line[0].isspace()]
        self.assertEqual(headers, ["ardupilot", "ardupilot-jsbsim", "px4-sih", "px4-jsbsim"])
        for suffix in ("sitl", "jsbsim", "jsbsim-split", "px4-sih", "px4-jsbsim", "px4-jsbsim-split"):
            self.assertIn(f"compose.{suffix}.yml", listing)
        for word in ("single", "fleet", "sitl-0", "sitl-1", "sitl-2"):
            self.assertIn(word, listing)
        self.assertEqual(listing.count("combined (default)"), 2)
        self.assertEqual(listing.count("physics"), 2)


# Only the three exact forms below are allowed. Configuration includes unrelated
# fields so dumping the entire Compose render can't accidentally pass.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["LOG"], "a") as out:
    print(json.dumps(args), file=out)
case = os.environ.get("CASE")

def fail(message):
    sys.exit(message)

if args == ["context", "show"]:
    if case == "timeout":
        time.sleep(30)
    print("lab")
elif (args[:3] == ["compose", "--env-file", "/dev/null"] and args[3:4] == ["-f"]
      and args[5:] == ["config", "--format", "json"]):
    file = Path(args[4])
    if not file.is_file():
        fail("wrong working directory")
    if case == "no-compose":
        fail("docker: 'compose' is not a docker command.")
    data = json.loads(os.environ["LAYOUTS"])[file.name]
    if file.name == "compose.sitl.yml":
        if case == "render":
            fail("invalid compose config")
        if case == "json":
            print("not JSON")
            sys.exit(0)
        if case == "service":
            data.pop("sitl-1")
        if case == "field":
            data["sitl-0"] = None
    print(json.dumps({"services": {s: {"image": ref, "environment": {"TEST": "unrelated-value"}}
                                   for s, ref in data.items()}}))
elif args[:5] == ["image", "inspect", "--format", "{{.Id}}", "--"] and len(args) == 6:
    ref = args[-1]
    if case == "offline":
        fail("Cannot connect to the Docker daemon")
    if ref == "lab/copter:1":
        if case in ("missing", "object"):
            kind = "image" if case == "missing" else "object"
            fail(f"Error response from daemon: No such {kind}: {ref}")
        if case == "denied":
            fail("permission denied")
        if case == "unknown":
            fail("unexpected failure")
        if case == "bad-id":
            print("sha256:")
            sys.exit(0)
    print("sha256:" + "a" * 64)
else:
    fail("unexpected Docker command")
'''


class ImageTests(CommandTests):
    def setUp(self):
        super().setUp()
        self.docker.write_text(FAKE)
        self.layouts = {
            "compose.sitl.yml": {f"sitl-{i}": "lab/copter:1" for i in range(3)},
            "compose.jsbsim.yml": {"sitl": "lab/copter:combined"},
            "compose.jsbsim-split.yml": {"sitl": "lab/copter:split", "physics": "lab/fdm:copter"},
            "compose.px4-sih.yml": {"px4": "lab/sih:trial"},
            "compose.px4-jsbsim.yml": {"px4": "lab/px4:combined"},
            "compose.px4-jsbsim-split.yml": {"px4": "lab/px4:split", "physics": "lab/physics:trial"},
        }

    def inventory(self, case="", code=0, **env):
        result = self.invoke("images", code=code, LAYOUTS=json.dumps(self.layouts), CASE=case, **env)
        self.calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual(self.calls[0], ["context", "show"])
        self.assertNotIn("unrelated-value", result.stdout + result.stderr)
        self.inspected = []
        for call in self.calls[1:]:
            if call[0] == "compose":
                self.assertEqual(call, ["compose", "--env-file", os.devnull, "-f", call[4], "config", "--format", "json"])
                self.assertIn(Path(call[4]).name, self.layouts)
            else:
                self.assertEqual(call, ["image", "inspect", "--format", "{{.Id}}", "--", call[-1]])
                self.inspected.append(call[-1])
        return result

    def test_inventory_by_service(self):
        sentinel = self.work / "run"
        sentinel.mkdir()
        (sentinel / "keep").write_text("retained")
        config = self.work / ".env"
        config.write_text("PX4_SIH_IMAGE=unrelated:local\n")
        out = self.inventory(PX4_SIH_IMAGE="lab/sih:trial", PX4_JSBSIM_PHYSICS_IMAGE="lab/physics:trial",
                             SITL_RUN_DIR=str(sentinel)).stdout
        self.assertIn("context: lab", out)
        self.assertIn("sha256:" + "a" * 64, out)
        self.assertIn("present", out)
        self.assertNotIn("unrelated", out)
        expected = {image for services in self.layouts.values() for image in services.values()}
        self.assertCountEqual(self.inspected, expected)
        for services in self.layouts.values():
            for service, image in services.items():
                self.assertTrue(any(service in line and image in line for line in out.splitlines()), out)
        self.assertEqual(config.read_text(), "PX4_SIH_IMAGE=unrelated:local\n")
        self.assertEqual(list(sentinel.iterdir()), [sentinel / "keep"])
        self.assertEqual((sentinel / "keep").read_text(), "retained")

    def test_unconfigured_and_missing_are_inventory_results(self):
        for case, env in (("missing", {}), ("object", {"PX4_SIH_IMAGE": ""})):
            with self.subTest(case=case):
                out = self.inventory(case, **env).stdout
                self.assertIn("unconfigured", out)
                self.assertIn("PX4_SIH_IMAGE", out)
                self.assertIn("px4-sih:sihsim-quadx-v1.16.0", out)
                self.assertNotIn("compose.px4-sih.yml", str(self.calls))
                self.assertNotIn("px4-sih:sihsim-quadx-v1.16.0", self.inspected)
                self.assertNotIn("lab/sih:trial", self.inspected)
                self.assertTrue(any("lab/copter:1" in line and "missing" in line for line in out.splitlines()))
                self.assertIn("lab/physics:trial", out)

    def test_independent_errors_preserve_other_results(self):
        for case in ("denied", "unknown", "bad-id", "render", "json", "field", "service"):
            with self.subTest(case=case):
                result = self.inventory(case, code=1)
                if case in ("denied", "unknown", "bad-id"):
                    self.assertIn("Cannot inspect image lab/copter:1", result.stderr)
                    self.assertEqual(self.inspected.count("lab/copter:1"), 1)
                else:
                    self.assertIn("Cannot render Compose file compose.sitl.yml", result.stderr)
                    self.assertNotIn("lab/copter:1", self.inspected)
                self.assertIn("unknown", result.stdout)
                self.assertNotIn("missing", result.stdout)
                self.assertIn("lab/physics:trial  present", result.stdout)

    def test_shared_failures_are_bounded(self):
        for case, diagnostic in (("timeout", "timed out"), ("offline", "Docker daemon"),
                                 ("no-compose", "Cannot render Compose file")):
            with self.subTest(case=case):
                result = self.inventory(case, code=1)
                self.assertIn(diagnostic, result.stderr)
                self.assertNotIn("missing", result.stdout)
                if case == "offline":
                    self.assertEqual(len(self.inspected), 1)
                    self.assertIn("lab/physics:trial  unknown", result.stdout)
                else:
                    self.assertEqual(len(self.calls), 1 if case == "timeout" else 2)
        self.docker.unlink()
        self.assertIn("Docker CLI", self.invoke("images", code=1).stderr)
