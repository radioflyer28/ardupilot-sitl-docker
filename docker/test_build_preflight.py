"""Host-only tests: all Docker calls go to an isolated, recording fake."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts/check-jsbsim-base.sh"
FAKE = r'''#!/bin/bash
printf '%s\n' "$*" >> "$LOG"
case "$*" in
    'context show') echo lab ;;
    'version --format '*) [[ $CASE != offline ]] || exit 1; echo '29.0 29.0' ;;
    'buildx version') [[ $CASE != no-buildx ]] ;;
    'buildx inspect')
        [[ $CASE != unknown ]] || { echo 'unsupported output'; exit 0; }
        echo 'Name: selected'
        echo "Driver: ${DRIVER:-docker}"
        echo 'Nodes:'
        echo 'Name: node0'
        echo "Endpoint: ${ENDPOINT:-lab}"
        echo 'Status: running'
        if [[ $CASE == multiple ]]; then echo 'Name: node1'; echo 'Endpoint: elsewhere'; fi ;;
    'image inspect '*)
        case $CASE in
            missing) echo "Error response from daemon: No such image: ${!#}" >&2; exit 1 ;;
            denied) echo 'permission denied' >&2; exit 1 ;;
            *) echo 'sha256:abc' ;;
        esac ;;
    *) echo "unexpected docker $*" >&2; exit 99 ;;
esac
'''


class BasePreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        docker = self.root / "docker"
        docker.write_text(FAKE)
        docker.chmod(0o755)
        self.log = self.root / "calls"
        self.env = {"PATH": f"{self.root}:{os.defpath}", "LOG": str(self.log)}

    def invoke(self, *args, **env):
        self.log.unlink(missing_ok=True)
        result = subprocess.run(["/bin/bash", HELPER, *args], cwd=ROOT, text=True,
                                capture_output=True, env={**self.env, **env}, timeout=5)
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        for call in calls:
            self.assertRegex(call, r"^(context show|version --format .*|buildx (version|inspect)|image inspect .*)$")
        return result, calls

    def test_missing_base(self):
        result, calls = self.invoke("px4-jsbsim", "custom:release", CASE="missing")
        self.assertNotEqual(result.returncode, 0)
        for token in ("px4-jsbsim", "custom:release", "lab", "selected", "missing", "load"):
            self.assertIn(token, result.stderr)
        self.assertTrue(calls[-1].endswith(" custom:release"))

    def test_exact_reference_and_driver(self):
        for profile in ("px4-jsbsim", "ardupilot-jsbsim"):
            result, calls = self.invoke(profile, "repo/name:tag")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(calls), 5)
            self.assertTrue(calls[-1].endswith(" repo/name:tag"))
            for token in (profile, "repo/name:tag", "lab", "selected", "sha256:abc"):
                self.assertIn(token, result.stdout)

    def test_environment_failures_are_not_missing_images(self):
        empty = self.root / "empty"
        empty.mkdir()
        for env, message in (({"PATH": str(empty)}, "Docker CLI"), ({"CASE": "offline"}, "server"),
                             ({"CASE": "no-buildx"}, "Buildx"), ({"CASE": "unknown"}, "builder"),
                             ({"DRIVER": "docker-container"}, "driver"), ({"ENDPOINT": "other"}, "builder"),
                             ({"CASE": "multiple"}, "builder"), ({"CASE": "denied"}, "permission denied")):
            with self.subTest(env=env):
                result, calls = self.invoke("px4-jsbsim", "base:1", **env)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertNotIn("image is missing", result.stderr)
                if env.get("CASE") != "denied":
                    self.assertFalse(any(c.startswith("image inspect") for c in calls))

    def test_invalid_args_never_invoke_docker(self):
        for args in ((), ("unknown", "base"), ("px4-jsbsim", ""), ("px4-jsbsim", "--help")):
            result, calls = self.invoke(*args)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(calls, [])

    def test_documented_preflight_stops_the_build(self):
        for path in ("README.md", "docs/ARDUCOPTER_JSBSIM.md", "docs/PX4_JSBSIM.md"):
            commands = (ROOT / path).read_text().replace("\\\n", " ")
            chains = re.findall(r'^base=([^\n]+)\nscripts/check-jsbsim-base.sh ([^\n]+)', commands, re.M)
            self.assertEqual(len(chains), 2, path)
            for base, chain in chains:
                profile = chain.split()[0]
                arg = "PX4_IMAGE" if profile == "px4-jsbsim" else "ARDUPILOT_IMAGE"
                self.assertIn(f'--build-arg "{arg}=$base"', chain)
                self.assertIn('"$base" &&', chain)
                self.assertIn("docker buildx build", chain)
                self.log.unlink(missing_ok=True)
                # Exercise the documented gate, never execute Markdown commands.
                result = subprocess.run(['bash', '-c', '"$1" "$2" "$3" && docker buildx build',
                                         'example', HELPER, profile, base], cwd=ROOT,
                                        env={**self.env, 'CASE': 'missing'}, capture_output=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("buildx build", self.log.read_text())
