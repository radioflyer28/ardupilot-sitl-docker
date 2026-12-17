"""Executable tests in a disposable checkout with only a recording Docker fake."""
import json
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
from unittest.mock import patch

from scripts.test_doctor import BUILDER, BUILDX, CONTEXT, ENDPOINT, LOCAL, SERVER, inspect, render
from scripts.test_sitl import CommandTests, ROOT


OLD = 'sha256:' + 'a' * 64
NEW = 'sha256:' + 'b' * 64
COPTER = 'ardupilot-sitl:copter-4.6.3'
SIH = 'px4-sih:sihsim-quadx-v1.16.0'
F05 = ('docker', 'version', '--format', '{{.Client.Version}} {{.Server.Version}}')

# Responses are exact argument arrays. A sequence models a tag changing in the
# local store. Record forbidden calls even if a caller ignores their failures.
FAKE = r'''#!/usr/bin/env python3
import json, os, re, sys
from pathlib import Path
cmd = ['docker', *sys.argv[1:]]
log = Path(os.environ['LOG'])
state = json.loads(Path(os.environ['FIXTURE']).read_text())
calls = list(map(json.loads, log.read_text().splitlines())) if log.exists() else []
owner = log.with_name('owner')
if cmd[1] == 'run':
    cid = cmd.index('--cidfile') + 1
    label = cmd.index('--label') + 1
    path = Path(cmd[cid])
    assert path.resolve().is_relative_to(log.parent) and not path.exists()
    assert re.fullmatch(r'sitl.validation=[0-9a-f]{32}', cmd[label])
    owner.write_text(cmd[label].split('=')[1])
    if not os.getenv('NO_ID'):
        path.write_text('c' * 64)
    cmd[cid], cmd[label] = '<cidfile>', 'sitl.validation=<owner>'
with log.open('a') as stream:
    print(json.dumps(cmd), file=stream)
responses = state.get(json.dumps(cmd))
if not responses:
    print('unexpected command', file=sys.stderr)
    sys.exit(99)
code, message = responses[min(calls.count(cmd), len(responses)-1)]
if message == '<owned>':
    message = 'c' * 64 + ' ' + owner.read_text()
print(message, file=sys.stderr if code else sys.stdout)
sys.exit(code)
'''


class PrepareFixture(CommandTests):
    def setUp(self):
        super().setUp()
        self.root = self.work / 'temporary checkout'
        self.root.mkdir()
        (self.root / 'scripts').mkdir()
        for pattern in ('sitl', 'scripts/sitl_*.py', 'scripts/*.sh', 'compose.*yml', 'Dockerfile*', 'env.list'):
            for src in ROOT.glob(pattern):
                shutil.copy2(src, self.root / src.relative_to(ROOT))
        for tool in ('bash', 'dirname', 'tr', 'mkdir'):
            (self.work / tool).symlink_to(shutil.which(tool))
        self.docker.write_text(FAKE)
        self.retained = self.root / 'artifacts' / 'work' / 'status.json'
        self.retained.parent.mkdir(parents=True)
        self.retained.write_text('keep')
        self.responses = {CONTEXT: [(0, 'lab')], ENDPOINT: [(0, 'unix:///example.sock')],
                          SERVER: [(0, '29.0 linux')], BUILDX: [(0, 'buildx version')],
                          BUILDER: [(0, LOCAL)], F05: [(0, '29.0 29.0')]}

    def cli(self, *args, code=0, **env):
        self.log.unlink(missing_ok=True)
        fixture = self.work / 'responses.json'
        fixture.write_text(json.dumps({json.dumps(k): v for k, v in self.responses.items()}))
        result = subprocess.run([self.root / 'sitl', *args], cwd=self.work, timeout=15,
                                env={'PATH': str(self.work), 'LOG': str(self.log), 'FIXTURE': str(fixture),
                                     'TMPDIR': str(self.work), **env},
                                text=True, capture_output=True)
        self.calls = [tuple(json.loads(line)) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        for call in self.calls:
            self.assertIn(call, self.responses, f'Unexpected command: {call}')
        self.assertEqual(self.retained.read_text(), 'keep')
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result


class SelectionTests(PrepareFixture):
    def test_offline_help(self):
        for command in ('build', 'validate'):
            with self.subTest(command=command):
                self.assertIn('--split', self.cli(command, '--help').stdout)
                self.assertFalse(self.calls)

    def test_bad_usage_never_reaches_docker(self):
        for args in ('build', 'validate', 'build unknown', 'validate unknown', 'build ardupilot --fleet',
                     'build px4-sih --with-base', 'build ardupilot --split', 'validate px4-sih --fleet',
                     'validate ardupilot --split', 'validate px4-jsbsim --with-base',
                     'validate px4-jsbsim --rebuild', 'validate ardupilot --fleet --split'):
            with self.subTest(args=args):
                self.assertIn('usage:', self.cli(*args.split(), code=2).stderr)
                self.assertFalse(self.calls)
        self.assertFalse((self.root / 'dist').exists())

    def test_recording_guard(self):
        self.responses.clear()
        with self.assertRaisesRegex(AssertionError, 'Unexpected command'):
            self.cli('images', code=1)

    def test_all_layouts_reach_engine_check(self):
        self.responses[CONTEXT] = [(1, 'unavailable')]
        for command in ('build', 'validate'):
            for layout in ('ardupilot', 'px4-sih', 'ardupilot-jsbsim', 'px4-jsbsim',
                           'ardupilot-jsbsim --split', 'px4-jsbsim --split'):
                with self.subTest(command=command, layout=layout):
                    self.cli(command, *layout.split(), code=1, PX4_SIH_IMAGE=SIH)
                    self.assertEqual(self.calls, [CONTEXT])
        self.cli('validate', 'ardupilot', '--fleet', code=1)
        self.cli('build', 'px4-jsbsim', '--with-base', '--rebuild', code=1)


# The build table must stay aligned with both public scripts and Compose, not
# just with a second copy of the host command's constants.
LAYOUTS = {
    'ardupilot': (COPTER,), 'px4-sih': (SIH,),
    'ardupilot-jsbsim': ('ardupilot-sitl:qualify-4.6.3-jsbsim-local',),
    'ardupilot-jsbsim --split': ('ardupilot-sitl:qualify-4.6.3-jsbsim-split', 'jsbsim:qualify-1.3.3-split'),
    'px4-jsbsim': ('px4-jsbsim:qualify-v1.16.0-local',),
    'px4-jsbsim --split': ('px4-jsbsim:qualify-v1.16.0-split', 'px4-jsbsim:qualify-v1.16.0-physics'),
}


def missing(tag):
    return (1, 'Error response from daemon: No such image: ' + tag)


def release(tag, cache=None):
    if tag == COPTER:
        file = 'Dockerfile'
        params = ('ARDUPILOT_REF=Copter-4.6.3', 'WAF_TARGET=copter')
    else:
        file = 'Dockerfile.px4-sih'
        params = ('PX4_REF=v1.16.0', 'PX4_SIM_MODEL=sihsim_quadx', 'PX4_BUILD_TARGET=px4_sitl',
                  'PX4_BUILD_DIR=px4_sitl_default')
    cache = cache or ('.buildx-cache' if tag == COPTER else '.buildx-cache/px4-sih')
    args = [value for param in params for value in ('--build-arg', param)]
    return ('docker', 'buildx', 'build', '-f', file, *args, '--cache-to', f'type=local,dest={cache},mode=max',
            '-t', tag, '--output', 'type=docker,compression=zstd,compression-level=3,force-compression=true', '.')


def derived(tag, target, base):
    file, arg = ('Dockerfile.jsbsim', 'ARDUPILOT_IMAGE') if base == COPTER else ('Dockerfile.px4-jsbsim', 'PX4_IMAGE')
    extra = () if target == 'simulator' else ('--build-arg', f'{arg}={base}')
    return ('docker', 'buildx', 'build', '--target', target, '--load', '-f', file, *extra, '-t', tag, '.')


class BuildFixture(PrepareFixture):
    def output(self, tag, command, *, existing=False):
        before = [(0, OLD)] if existing else [missing(tag)] * 2
        self.responses[inspect(tag)] = [*before, (0, NEW)]
        self.responses[command] = [(0, 'fake build')]

    def builds(self):
        return [c for c in self.calls if c[:3] == ('docker', 'buildx', 'build')]


class RecipeTests(BuildFixture):
    def test_recipe_contracts(self):
        from scripts.sitl_discovery import selection
        from scripts.sitl_build import recipes
        for choice, tags in LAYOUTS.items():
            profile = choice.split()[0]
            deployment, _ = selection(profile, '--split' in choice)
            plans = recipes(profile, deployment)
            self.assertEqual(tuple(plan.tag for plan in plans), tags)
            compose = (ROOT / deployment.file).read_text()
            for plan in plans:
                self.assertIn('${' + plan.variable + (':?' if plan.tag == SIH else ':-' + plan.tag + '}'), compose)
                if plan.target:
                    self.assertIn(' AS ' + plan.target + '\n', (ROOT / plan.dockerfile).read_text())

    def test_selected_overrides(self):
        for choice, key in [('ardupilot', 'ARDUPILOT_SITL_IMAGE'), ('px4-sih', 'PX4_SIH_IMAGE'),
                            ('ardupilot-jsbsim', 'ARDUCOPTER_JSBSIM_IMAGE'), ('px4-jsbsim', 'PX4_JSBSIM_IMAGE'),
                            ('ardupilot-jsbsim --split', 'JSBSIM_IMAGE'), ('px4-jsbsim --split', 'PX4_JSBSIM_PHYSICS_IMAGE')]:
            result = self.cli('build', *choice.split(), '--rebuild', code=1, **{key: 'custom:trial'})
            self.assertIn(key, result.stderr)
            self.assertFalse(self.builds())
        self.responses[inspect(COPTER)] = [(0, OLD)]
        self.cli('build', 'ardupilot', PX4_SIH_IMAGE='other:tag', ARDUPILOT_SITL_IMAGE=COPTER)

    def test_bad_prerequisites(self):
        self.responses[inspect(COPTER)] = [missing(COPTER)]
        for command, reply, stage in [(SERVER, (0, '29 windows'), 'Linux'), (SERVER, (1, 'denied'), 'server'),
                                      (BUILDX, (1, 'not installed'), 'Buildx')]:
            saved = self.responses[command]
            self.responses[command] = [reply]
            self.assertIn(stage, self.cli('build', 'ardupilot', code=1).stderr)
            self.responses[command] = saved
        self.assertIn('Storage', self.cli('build', 'ardupilot', code=1, CACHE_DIR=str(self.retained)).stderr)
        (self.work / 'tr').unlink()
        self.assertIn('tr', self.cli('build', 'ardupilot', code=1).stderr)


class ReuseTests(BuildFixture):
    def test_reuse_no_build_tools(self):
        for choice, tags in LAYOUTS.items():
            for tag in tags:
                self.responses[inspect(tag)] = [(0, OLD)]
            result = self.cli('build', *choice.split())
            self.assertEqual(self.calls, [CONTEXT, ENDPOINT, SERVER, *map(inspect, tags)])
            self.assertIn('Reused', result.stdout)
            self.assertIn(OLD, result.stdout)
            self.assertIn('./sitl validate ' + choice, result.stdout)
            if choice == 'px4-sih':
                self.assertIn('export PX4_SIH_IMAGE=' + SIH, result.stdout)

    def test_inspection_failures_block_all_outputs(self):
        first, second = LAYOUTS['ardupilot-jsbsim --split']
        self.responses[inspect(first)] = [missing(first)]
        for result in [(1, 'permission denied'), (0, 'bad id'), (1, 'No such image: other'), (1, 'timed out')]:
            self.responses[inspect(second)] = [result]
            err = self.cli('build', 'ardupilot-jsbsim', '--split', '--with-base', code=1).stderr
            self.assertIn(second, err)
            self.assertIn('unknown', err)
            self.assertNotIn(BUILDX, self.calls)

    def test_newly_supplied_tag_is_not_overwritten(self):
        self.responses[inspect(SIH)] = [missing(SIH), (0, OLD)]
        self.assertIn('Reused', self.cli('build', 'px4-sih').stdout)
        self.assertFalse(self.builds())

    def test_rebuild_existing_tag(self):
        self.output(COPTER, release(COPTER), existing=True)
        result = self.cli('build', 'ardupilot', '--rebuild')
        self.assertEqual(self.builds(), [release(COPTER)])
        self.assertIn(NEW, result.stdout)

    def test_only_missing_simulator(self):
        for profile, base in [('ardupilot-jsbsim', COPTER), ('px4-jsbsim', SIH)]:
            auto, physics = LAYOUTS[profile + ' --split']
            self.responses[inspect(auto)] = [(0, OLD)]
            command = derived(physics, 'simulator', base)
            self.output(physics, command)
            self.cli('build', profile, '--split', '--with-base')
            self.assertEqual(self.builds(), [command])
            self.assertNotIn(inspect(base), self.calls)
            self.assertNotIn(F05, self.calls)


class ReleaseTests(BuildFixture):
    def test_local_release_wrappers(self):
        for profile, tag in [('ardupilot', COPTER), ('px4-sih', SIH)]:
            command = release(tag, 'cache dir')
            self.output(tag, command)
            result = self.cli('build', profile, IMAGE_OUTPUT='registry', IMAGE_REPO='not-used', TAG='other',
                              DOCKERFILE='other', PX4_REPO='not-used', PX4_BUILD_TARGET='bad', CACHE_DIR='cache dir',
                              ZSTD_LEVEL='9', OUTPUT_DIR='unused')
            self.assertEqual(self.builds(), [command])
            self.assertIn(NEW, result.stdout)
            self.assertIn('./sitl validate ' + profile, result.stdout)
            self.assertTrue((self.root / 'dist/images').is_dir())
            self.assertFalse(list((self.root / 'dist/images').iterdir()))
            self.assertFalse((self.work / 'dist').exists())

    def test_build_and_postcheck_failure(self):
        command = release(COPTER)
        self.output(COPTER, command)
        for reply in [(1, 'build failed'), (0, 'no output')]:
            self.responses[command] = [reply]
            self.responses[inspect(COPTER)] = [missing(COPTER)]
            result = self.cli('build', 'ardupilot', code=1)
            self.assertIn(COPTER, result.stderr)
            self.assertNotIn('./sitl validate', result.stdout)


class DerivedTests(BuildFixture):
    def test_missing_base_requires_permission(self):
        for profile, base in [('ardupilot-jsbsim', COPTER), ('px4-jsbsim', SIH)]:
            tag, = LAYOUTS[profile]
            self.responses[inspect(tag)] = [missing(tag)]
            self.responses[inspect(base)] = [missing(base)]
            result = self.cli('build', profile, code=1)
            self.assertIn(base, result.stderr)
            self.assertIn('--with-base', result.stderr)
            self.assertIn('./sitl build ' + ('ardupilot' if base == COPTER else 'px4-sih'), result.stderr)
            self.assertFalse(self.builds())
            self.output(base, release(base))
            command = derived(tag, 'combined', base)
            self.output(tag, command)
            self.cli('build', profile, '--with-base')
            self.assertEqual(self.builds(), [release(base), command])
            self.assertLess(self.calls.index(release(base)), self.calls.index(F05))
            self.assertLess(self.calls.index(F05), self.calls.index(command))
            self.assertIn(inspect(base), self.calls[self.calls.index(F05):self.calls.index(command)])

    def test_prerequisite_failures(self):
        tag, = LAYOUTS['px4-jsbsim']
        self.responses[inspect(tag)] = [missing(tag)]
        self.responses[inspect(SIH)] = [missing(SIH)]
        self.responses[BUILDER] = [(0, LOCAL.replace('Driver: docker', 'Driver: remote'))]
        self.assertIn('builder', self.cli('build', 'px4-jsbsim', '--with-base', code=1).stderr)
        self.responses[BUILDER] = [(0, LOCAL)]
        self.responses[inspect(SIH)] = [(1, 'denied')]
        self.assertIn('unknown', self.cli('build', 'px4-jsbsim', '--with-base', code=1).stderr)
        self.responses[inspect(SIH)] = [missing(SIH)]
        for reply in [(1, 'failed'), (0, 'not loaded')]:
            self.responses[release(SIH)] = [reply]
            self.cli('build', 'px4-jsbsim', '--with-base', code=1)
            self.assertEqual(self.builds(), [release(SIH)])
            self.assertNotIn(F05, self.calls)
        self.responses[inspect(SIH)] = [(0, OLD)]
        self.responses[F05] = [(1, 'connection error')]
        self.cli('build', 'px4-jsbsim', '--with-base', code=1)
        self.assertFalse(self.builds())

    def test_split_rebuild_and_partial_failure(self):
        for profile, base in [('ardupilot-jsbsim', COPTER), ('px4-jsbsim', SIH)]:
            auto, physics = LAYOUTS[profile + ' --split']
            commands = [derived(auto, 'autopilot', base), derived(physics, 'simulator', base)]
            self.responses[inspect(base)] = [(0, OLD)]
            self.output(auto, commands[0], existing=True)
            self.output(physics, commands[1], existing=True)
            for code in (0, 1):
                self.responses[commands[1]] = [(code, 'simulator')]
                result = self.cli('build', profile, '--split', '--rebuild', '--with-base', code=code)
                self.assertEqual(self.builds(), commands)
                self.assertIn(NEW, result.stdout)
                self.assertIn(auto, result.stdout)
                self.assertEqual('./sitl validate ' + profile + ' --split' in result.stdout, not code)


CID = 'c' * 64
OWNER = ('docker', 'container', 'inspect', '--format', '{{.Id}} {{index .Config.Labels "sitl.validation"}}', CID)
REMOVE = ('docker', 'container', 'rm', '-f', CID)
GONE = (1, 'Error: No such container: ' + CID)
VALID = 'run-sitl: configuration valid'


class ValidationFixture(BuildFixture):
    def setUp(self):
        super().setUp()
        self.inputs = self.root / 'configs' / 'examples'
        self.inputs.mkdir(parents=True)
        (self.inputs / 'test plan').write_text('read by installed validator only')
        (self.root / '.env').write_text('PX4_SIH_IMAGE=unwanted:test\n')
        self.responses[OWNER] = [GONE]
        self.responses.pop(BUILDX)
        self.responses.pop(BUILDER)
        self.responses.pop(F05)

    def layout(self, choice, image_id=OLD, model='', override=None):
        profile = choice.split()[0]
        split = '--split' in choice
        px4 = profile.startswith('px4')
        tags = LAYOUTS[choice.replace(' --fleet', '')]
        tag = override or tags[0]
        file = {'ardupilot': 'sitl', 'ardupilot-jsbsim': 'jsbsim'}.get(profile, profile)
        self.render = render(file + ('-split' if split else ''))
        self.data = {'name': 'example', 'services': {}}
        self.runs = []
        services = self.data['services']
        for i in range(3 if profile == 'ardupilot' else 1):
            name = f'sitl-{i}' if profile == 'ardupilot' else ('px4' if px4 else 'sitl')
            env = {'INSTANCE': str(i), 'SYSID': str(i+1)}
            volumes = [{'type': 'volume', 'source': 'retained', 'target': '/runs'}]
            services[name] = {'image': tag, 'environment': env, 'volumes': volumes,
                              'ports': [{'published': '12345', 'protocol': 'udp'}]}
            if px4:
                env.update(MODEL=model if profile == 'px4-sih' else 'jsbsim_quadrotor_x',
                           MISSION_FILE='test plan', SITL_CONFIG_DIR='/configs')
                volumes.append({'type': 'bind', 'source': str(self.inputs), 'target': '/configs', 'read_only': True})
            else:
                env.update(VEHICLE='ArduCopter', FRAME='quad', SPEEDUP='1')
            if 'jsbsim' in profile:
                env.update(DYNAMICS_BACKEND='jsbsim', JSBSIM_DEPLOYMENT='external' if split else 'local')
            if split:
                volumes.append({'type': 'volume', 'target': '/physics', 'read_only': True})
                env.update(JSBSIM_HOST='physics')
                services['physics'] = {'image': tags[1], 'command': ['--run-dir', '/physics']}
                self.responses[inspect(tags[1])] = [(0, NEW)]
            if i and '--fleet' not in choice:
                continue
            options = [v for k in sorted(env) for v in ('--env', f'{k}={env[k]}')]
            if px4:
                options += ['--mount', f'type=bind,src={self.inputs},dst=/configs,readonly']
            run = ('docker', 'run', '--rm', '--pull=never', '--network=none', '--no-healthcheck',
                   '--cidfile', '<cidfile>', '--label', 'sitl.validation=<owner>', *options, image_id, '--validate')
            self.runs.append(run)
            response = {'family': 'px4', 'sysid': 1, 'physics': None}
            if 'JSBSIM_DEPLOYMENT' in env:
                response['physics'] = {'deployment': env['JSBSIM_DEPLOYMENT']}
                response['resolution'] = {'phase': 'preview', 'deferred': ['physics_instance', 'parameters']}
            self.responses[run] = [(0, json.dumps(response) if px4 else VALID)]
        self.responses[inspect(tag)] = [(0, image_id)]
        self.responses[self.render] = [(0, json.dumps(self.data))]

    def invoked(self):
        return [call for call in self.calls if call[1] == 'run']


class ValidationInputTests(ValidationFixture):
    def test_unconfigured_or_bad_render(self):
        self.assertIn('PX4_SIH_IMAGE', self.cli('validate', 'px4-sih', code=1).stderr)
        self.assertNotIn(render('px4-sih'), self.calls)
        self.layout('ardupilot --fleet')
        for key, value in [('environment', {'SYSID': None}), ('volumes', [{'type': 'bind'}]), ('command', ['run'])]:
            self.layout('ardupilot --fleet')
            self.data['services']['sitl-2'][key] = value
            self.responses[self.render] = [(0, json.dumps(self.data))]
            self.cli('validate', 'ardupilot', '--fleet', code=1)
            self.assertFalse(self.invoked())
        self.responses[self.render] = [(1, 'private-value')]
        result = self.cli('validate', 'ardupilot', code=1)
        self.assertIn('compose.sitl.yml', result.stderr)
        self.assertNotIn('private-value', result.stderr)

    def test_all_images_before_validation(self):
        self.layout('px4-jsbsim --split')
        for tag in LAYOUTS['px4-jsbsim --split']:
            for reply, text in [(missing(tag), 'missing'), ((1, 'inspection denied'), 'unknown')]:
                self.responses[inspect(tag)] = [reply]
                result = self.cli('validate', 'px4-jsbsim', '--split', code=1)
                self.assertIn(text, result.stderr)
                self.assertIn(tag, result.stderr)
                self.assertFalse(self.invoked())
            self.responses[inspect(tag)] = [(0, OLD)]

    def test_unavailable_inputs(self):
        self.layout('px4-sih')
        self.assertIn('remote', self.cli('validate', 'px4-sih', code=1, PX4_SIH_IMAGE=SIH,
                                         DOCKER_HOST='ssh://host').stderr)
        self.assertFalse(self.invoked())
        (self.inputs / 'test plan').unlink()
        self.assertIn('MISSION_FILE', self.cli('validate', 'px4-sih', code=1, PX4_SIH_IMAGE=SIH).stderr)
        self.assertFalse(self.invoked())
        self.inputs.rmdir()
        self.cli('validate', 'px4-sih', code=1, PX4_SIH_IMAGE=SIH)
        self.assertFalse(self.inputs.exists())
        self.layout('ardupilot')
        (self.root / 'env.list').unlink()
        self.assertIn('env.list', self.cli('validate', 'ardupilot', code=1).stderr)
        self.assertFalse(self.invoked())


class InstalledTests(ValidationFixture):
    def test_all_selections(self):
        for choice in (*LAYOUTS, 'ardupilot --fleet'):
            with self.subTest(choice=choice):
                self.layout(choice)
                result = self.cli('validate', *choice.split(), PX4_SIH_IMAGE=SIH)
                self.assertEqual(self.invoked(), self.runs)
                self.assertEqual(self.calls.count(OWNER), len(self.runs))
                self.assertEqual([call for call in self.calls if call[1] == 'compose'], [self.render])
                self.assertEqual('presence only' in result.stdout, '--split' in choice)
                self.assertNotIn('ready', result.stdout.lower())
                self.assertEqual((self.inputs / 'test plan').read_text(), 'read by installed validator only')
                if choice == 'ardupilot --fleet':
                    self.assertEqual(self.calls.count(inspect(COPTER)), 1)
                    self.assertIn('sitl-2', result.stdout)

    def test_sih_explicit_selection(self):
        self.layout('px4-sih', model='sihsim_airplane', override='lab:custom')
        self.cli('validate', 'px4-sih', PX4_SIH_IMAGE='lab:custom', MODEL='sihsim_airplane', PX4_SIM_MODEL='ignore')
        self.assertEqual(self.invoked(), self.runs)
        self.assertNotIn(inspect(SIH), self.calls)

    def test_failed_or_wrong_validator(self):
        self.layout('ardupilot --fleet')
        for reply in [(1, 'invalid frame'), (0, 'not the installed validator')]:
            self.responses[self.runs[1]] = [reply]
            result = self.cli('validate', 'ardupilot', '--fleet', code=1)
            self.assertIn('sitl-1', result.stderr)
            self.assertIn('sitl-2', result.stderr)
            if reply[0]:
                self.assertIn('invalid frame', result.stderr)
            self.assertEqual(self.invoked(), self.runs[:2])
        self.layout('px4-sih')
        for message in ('not json', '[]', '{"family":"other"}', VALID, '{"family":"px4","sysid":0}',
                        '{"family":"px4","sysid":1,"physics":{"deployment":"local"}}'):
            self.responses[self.runs[0]] = [(0, message)]
            self.cli('validate', 'px4-sih', code=1, PX4_SIH_IMAGE=SIH)

    def test_cleanup_ownership(self):
        self.layout('ardupilot')
        for reply in [(0, CID + ' unrelated'), (1, 'unavailable'), (0, 'bad id')]:
            self.responses[OWNER] = [reply]
            self.assertIn('cleanup', self.cli('validate', 'ardupilot', code=1).stderr)
            self.assertNotIn(REMOVE, self.calls)
        self.cli('validate', 'ardupilot', NO_ID='1', code=1)
        self.assertNotIn(OWNER, self.calls)
        self.responses[OWNER] = [(0, '<owned>'), GONE]
        self.responses[REMOVE] = [(0, CID)]
        self.cli('validate', 'ardupilot')
        self.assertEqual(self.calls[-3:], [OWNER, REMOVE, OWNER])
        self.responses[REMOVE] = [(1, 'refused')]
        self.responses[OWNER] = [(0, '<owned>')]
        self.assertIn('cleanup', self.cli('validate', 'ardupilot', code=1).stderr)

    def test_timeout_and_interrupt_only_clean_owned_id(self):
        from scripts import sitl_validate
        original = signal.getsignal(signal.SIGTERM)
        for failure in (subprocess.TimeoutExpired('docker', 30), KeyboardInterrupt(), 'terminate'):
            def interrupted(cmd, **kwargs):
                self.assertGreater(kwargs['timeout'], 0)
                Path(cmd[cmd.index('--cidfile') + 1]).write_text(CID)
                self.owner = cmd[cmd.index('--label') + 1].split('=')[1]
                if failure == 'terminate':
                    signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
                raise failure

            def cleanup(*args):
                if ('docker', *args) == REMOVE:
                    self.removed = True
                    return CID
                self.assertEqual(('docker', *args), OWNER)
                if self.removed:
                    raise RuntimeError(GONE[1])
                return CID + ' ' + self.owner

            self.removed = False
            with patch.object(sitl_validate.subprocess, 'run', side_effect=interrupted), \
                    patch.object(sitl_validate, 'docker', side_effect=cleanup):
                with self.assertRaisesRegex(RuntimeError, 'timed out|interrupted'):
                    sitl_validate.run_validator(OLD, [])
            self.assertTrue(self.removed)
            self.assertIs(signal.getsignal(signal.SIGTERM), original)


class WorkflowTests(ValidationFixture):
    def test_build_then_follow_printed_instructions(self):
        for choice, tags in LAYOUTS.items():
            with self.subTest(choice=choice):
                self.responses.update({BUILDX: [(0, 'buildx version')], BUILDER: [(0, LOCAL)], F05: [(0, '29 29')]})
                base = SIH if choice.startswith('px4') else COPTER
                self.output(base, release(base))
                args = choice.split()
                if 'jsbsim' in choice:
                    args.append('--with-base')
                    targets = ('autopilot', 'simulator') if len(tags) == 2 else ('combined',)
                    for tag, target in zip(tags, targets):
                        self.output(tag, derived(tag, target, base))
                output = self.cli('build', *args).stdout.splitlines()
                self.assertFalse(self.invoked())
                for tag in tags:
                    self.assertIn(f'Built {tag}  {NEW}', output)
                selection = {}
                if choice == 'px4-sih':
                    self.assertEqual(output[-2], 'export PX4_SIH_IMAGE=' + SIH)
                    selection['PX4_SIH_IMAGE'] = output[-2].split('=', 1)[1]
                self.assertEqual(output[-1], './sitl validate ' + choice)
                self.layout(choice, image_id=NEW)
                self.cli(*shlex.split(output[-1])[1:], **selection)
                self.assertEqual(self.invoked(), self.runs)
                self.assertFalse(self.builds())
