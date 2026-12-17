"""Offline doctor checks. Only exact fixture commands can succeed."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import sitl_doctor

from scripts.test_sitl import CommandTests


FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
cmd = [Path(sys.argv[0]).name, *sys.argv[1:]]
with open(os.environ['LOG'], 'a') as log:
    print(json.dumps(cmd), file=log)
responses = json.loads(Path(os.environ['FIXTURE']).read_text())
status, text = responses.get(json.dumps(cmd), (99, 'unexpected command'))
if status == 'timeout':
    time.sleep(30)
print(text, file=sys.stderr if status else sys.stdout)
sys.exit(status)
'''

CONTEXT = ('docker', 'context', 'show')
ENDPOINT = ('docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}')
SERVER = ('docker', 'version', '--format', '{{.Server.Version}} {{.Server.Os}}')
COMPOSE = ('docker', 'compose', 'version', '--short')
WAIT = ('docker', 'compose', 'up', '--help')
BUILDX = ('docker', 'buildx', 'version')
BUILDER = ('docker', 'buildx', 'inspect')
LOCAL = 'Name: local\nDriver: docker\nNodes:\nName: node0\nEndpoint: lab\nStatus: running'


def render(file):
    return ('docker', 'compose', '--env-file', '/dev/null', '-f', f'compose.{file}.yml', 'config', '--format', 'json')


def inspect(ref):
    return ('docker', 'image', 'inspect', '--format', '{{.Id}}', '--', ref)


class DoctorFixture(CommandTests):
    def setUp(self):
        super().setUp()
        self.docker.write_text(FAKE)
        self.fixture = self.work / 'fixture.json'
        self.responses = {
            ('docker', '--version'): (0, 'Docker version 29.0.0, build example'),
            CONTEXT: (0, 'lab'), ENDPOINT: (0, 'unix:///example/docker.sock'),
            SERVER: (0, '29.0.0 linux'), COMPOSE: (0, '5.7.0'),
            WAIT: (0, '  --wait   Wait for services to be healthy'),
            BUILDX: (0, 'github.com/docker/buildx v0.38.1'), BUILDER: (0, LOCAL),
        }

        self.inputs = self.work / 'inputs'
        self.inputs.mkdir()
        self.layouts = {
            'sitl': {f'sitl-{i}': 'example:copter' for i in range(3)},
            'jsbsim': {'sitl': 'example:combined'},
            'jsbsim-split': {'sitl': 'example:split', 'physics': 'example:physics'},
            'px4-sih': {'px4': 'lab/sih:trial'},
            'px4-jsbsim': {'px4': 'px4:combined'},
            'px4-jsbsim-split': {'px4': 'px4:split', 'physics': 'lab/physics:trial'},
        }
        for file, refs in self.layouts.items():
            services = {key: {'image': ref} for key, ref in refs.items()}
            if 'px4' in services:
                services['px4']['volumes'] = [
                    {'type': 'volume', 'source': 'unused-volume', 'target': '/run'},
                    {'type': 'bind', 'source': str(self.inputs), 'target': '/configs', 'read_only': True}]
            self.responses[render(file)] = (0, json.dumps({'name': 'lab-project', 'services': services}))
            for ref in refs.values():
                self.responses[inspect(ref)] = (0, 'sha256:' + 'b' * 64)

    def doctor(self, *args, code=0, **env):
        self.fixture.write_text(json.dumps({json.dumps(cmd): response for cmd, response in self.responses.items()}))
        result = self.invoke('doctor', *args, code=code, FIXTURE=str(self.fixture), **env)
        self.calls = [tuple(json.loads(line)) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        for call in self.calls:
            self.assertIn(call, self.responses)
        self.assertNotIn('private-value', result.stdout + result.stderr)
        return result


class HostTests(DoctorFixture):
    def test_usage_is_offline(self):
        help_text = self.doctor('--help').stdout
        for example in ('doctor ardupilot --fleet', 'doctor px4-jsbsim --split'):
            self.assertIn(example, help_text)
        self.assertFalse(self.calls)
        for args in [('unknown',), ('--fleet',), ('--split',), ('ardupilot', '--split'),
                     ('px4-sih', '--fleet'), ('ardupilot-jsbsim', '--split', '--fleet')]:
            with self.subTest(args=args):
                self.assertIn('usage:', self.doctor(*args, code=2).stderr)
                self.assertFalse(self.calls)

    def test_client_absent(self):
        self.docker.unlink()
        result = self.doctor(code=1)
        self.assertIn('Docker CLI', result.stderr)
        self.assertIn('Python', result.stdout)
        self.assertIn('SKIP', result.stdout)
        self.assertFalse(self.calls)

    def test_required_errors(self):
        for command, reply, message in (
                (CONTEXT, (1, 'private-value'), 'context'),
                (ENDPOINT, (0, ''), 'endpoint'),
                (SERVER, (1, 'Cannot connect to the Docker daemon'), 'Docker server: connection unavailable'),
                (SERVER, (1, 'permission denied'), 'permission'),
                (SERVER, (0, '29.0.0 windows'), 'Linux'),
                (SERVER, (0, 'invalid'), 'Docker server: invalid response'),
                (COMPOSE, (1, 'not available'), 'Compose version: unavailable'),
                (WAIT, (0, '--wait-timeout'), 'up --wait not found')):
            with self.subTest(command=command, reply=reply):
                original = self.responses[command]
                self.responses[command] = reply
                result = self.doctor(code=1)
                self.responses[command] = original
                self.assertIn(message, result.stderr)
                self.assertIn('FAIL', result.stderr)
                self.assertIn('SKIP', result.stdout)
                self.assertNotIn('image missing', result.stdout)
                self.assertNotIn('restart', (result.stdout + result.stderr).lower())

    def test_timeout(self):
        self.responses[SERVER] = ('timeout', '')
        result = self.doctor(code=1)
        self.assertIn('timed out', result.stderr)
        self.assertEqual(self.calls.count(SERVER), 1)

    def test_wsl_and_endpoint_hints(self):
        self.responses[SERVER] = (1, 'connection failed')
        result = self.doctor(code=1, WSL_DISTRO_NAME='TestUbuntu')
        self.assertIn('TestUbuntu', result.stdout)
        self.assertIn('WSL Integration', result.stderr)
        self.assertIn('/example/docker.sock', result.stderr)
        self.assertNotIn('/var/run/docker.sock', result.stderr)
        result = self.doctor(code=1, WSL_DISTRO_NAME='TestUbuntu', DOCKER_HOST='ssh://private-value@host')
        self.assertNotIn(ENDPOINT, self.calls)
        self.assertIn('DOCKER_HOST', result.stdout)
        self.assertNotIn('WSL Integration', result.stderr)
        self.assertNotIn('docker.sock', result.stderr)

    def test_nondefault_context(self):
        self.responses['docker', '--version'] = (0, 'Docker version 28.2.2, build 28.2.2-0ubuntu1~24.04.1')
        result = self.doctor(DOCKER_CONTEXT='lab', DOCKER_HOST='ssh://private-value@host')
        self.assertIn('Docker version 28.2.2', result.stdout)
        self.assertIn(ENDPOINT, self.calls)
        self.assertIn('lab', result.stdout)
        self.assertIn('0 failures', result.stdout)


class AdvisoryTests(DoctorFixture):
    def test_builder_and_optional_tools(self):
        self.responses[BUILDX] = (1, 'not available')
        result = self.doctor()
        self.assertNotIn(BUILDER, self.calls)
        for text in ('WARN', 'Buildx', 'zstd', 'mavproxy.py', '0 failures'):
            self.assertIn(text, result.stdout)
        self.responses[BUILDX] = (0, 'buildx version')
        self.responses[BUILDER] = (0, LOCAL.replace('Driver: docker', 'Driver: docker-container'))
        self.assertIn('local base', self.doctor().stdout)

    def test_only_running_local_node_matches(self):
        for text in ('', LOCAL.replace('lab', 'other'), LOCAL.replace('running', 'stopped'),
                     LOCAL + '\nName: node1\nEndpoint: lab\nStatus: running',
                     LOCAL.replace('Driver: docker', 'Driver: remote')):
            self.assertFalse(sitl_doctor.local_builder(text, 'lab')[1])
        summary, matches = sitl_doctor.local_builder(LOCAL, 'lab')
        self.assertTrue(matches)
        self.assertIn('driver=docker, endpoint=lab, status=running', summary)

    def test_storage_overrides_do_not_create_files(self):
        cache = self.work / 'absent' / 'cache'
        output = self.work / 'file'
        output.write_text('keep')
        result = self.doctor(CACHE_DIR=str(cache), OUTPUT_DIR=str(output))
        self.assertIn(str(cache), result.stdout)
        self.assertIn(f'WARN  Storage {output}', result.stdout)
        self.assertFalse(cache.parent.exists())
        self.assertEqual(output.read_text(), 'keep')

    def test_full_and_unwritable_storage(self):
        report = sitl_doctor.Report()
        with patch('os.access', return_value=False), patch('builtins.print'):
            sitl_doctor.storage(report, self.work)
        with patch('shutil.disk_usage') as usage, patch('builtins.print'):
            usage.return_value.free = 0
            sitl_doctor.storage(report, self.work)
        self.assertEqual((report.failures, report.warnings), (0, 2))


class DeploymentTests(DoctorFixture):
    def test_general_inventory(self):
        (self.work / '.env').write_text('PX4_SIH_IMAGE=ignored:implicit\n')
        self.responses[inspect('example:copter')] = (1, 'No such image: example:copter')
        result = self.doctor()
        self.assertIn('missing', result.stdout)
        self.assertIn('unconfigured', result.stdout)
        self.assertNotIn(render('px4-sih'), self.calls)
        self.assertEqual(self.calls.count(inspect('example:copter')), 1)
        result = self.doctor(PX4_SIH_IMAGE='lab/sih:trial', PX4_JSBSIM_PHYSICS_IMAGE='lab/physics:trial')
        for file in self.layouts:
            self.assertEqual(self.calls.count(render(file)), 1)
        self.assertIn('lab/sih:trial', result.stdout)
        self.assertIn('lab/physics:trial', result.stdout)

    def test_only_selected_images_required(self):
        for name, prefix in [('ardupilot-jsbsim', 'jsbsim'), ('px4-jsbsim', 'px4-jsbsim')]:
            with self.subTest(name=name):
                ref = self.layouts[prefix + '-split']['physics']
                self.responses[inspect(ref)] = (1, f'No such image: {ref}')
                self.doctor(name)
                self.assertEqual([c for c in self.calls if 'config' in c], [render(prefix)])
                self.assertEqual([c for c in self.calls if 'inspect' in c and 'image' in c],
                                 [inspect(next(iter(self.layouts[prefix].values())))])
                result = self.doctor(name, '--split', code=1)
                self.assertIn(ref, result.stderr)
                self.assertIn('missing', result.stderr)
                self.assertNotIn(render(prefix), self.calls)
                for image in self.layouts[prefix + '-split'].values():
                    self.assertIn(inspect(image), self.calls)

    def test_sih_selection_and_unknown(self):
        result = self.doctor('px4-sih', code=1, PX4_SIH_IMAGE='')
        self.assertIn('unconfigured', result.stderr)
        self.assertFalse(any('config' in c for c in self.calls))
        self.responses[inspect('lab/sih:trial')] = (1, 'denied: private-value')
        result = self.doctor('px4-sih', code=1, PX4_SIH_IMAGE='lab/sih:trial')
        self.assertIn('unknown', result.stderr)
        self.assertNotIn('missing', result.stderr)

    def test_single_fleet_and_render_error(self):
        for args, fleet in [((), False), (('--fleet',), True)]:
            text = self.doctor('ardupilot', *args).stdout
            self.assertIn('lab-project', text)
            self.assertIn('sitl-0', text)
            self.assertEqual('sitl-2' in text, fleet)
            self.assertEqual(self.calls.count(inspect('example:copter')), 1)
        self.responses[render('sitl')] = (0, 'invalid')
        self.assertIn('compose.sitl.yml', self.doctor('ardupilot', code=1).stderr)
        self.assertNotIn(inspect('example:copter'), self.calls)

    @patch('builtins.print')
    def test_unreadable_required_inputs(self, output):
        report = sitl_doctor.Report()
        with patch.object(sitl_doctor, 'ROOT', self.work), patch.object(sitl_doctor, 'render_deployment') as render_mock:
            sitl_doctor.check_deployments(report, 'ardupilot', False, False, True, False)
            render_mock.assert_not_called()
        self.assertEqual(report.failures, 1)
        config = json.loads(self.responses[render('px4-sih')][1])['services']['px4']
        with patch('os.access', return_value=False):
            sitl_doctor.check_px4_inputs(report, config, True)
        self.assertEqual(report.failures, 2)
        self.assertIn('env.list', str(output.call_args_list))
        self.assertIn('/configs', str(output.call_args_list))

    def test_inputs_only_below_mapped_directory(self):
        file = render('px4-jsbsim')
        data = json.loads(self.responses[file][1])
        service = data['services']['px4']
        (self.inputs / 'plan').write_text('not parsed by doctor')
        (self.inputs / 'outside').symlink_to(self.fixture)
        for plan, code in [('plan', 0), ('/configs/plan', 0), ('missing.plan', 1),
                           ('/container/plan', 1), ('../fixture.json', 1), ('outside', 1)]:
            with self.subTest(plan=plan):
                service['environment'] = {'MISSION_FILE': plan, 'FENCE_FILE': 'plan', 'RALLY_FILE': 'plan'}
                self.responses[file] = (0, json.dumps(data))
                result = self.doctor('px4-jsbsim', code=code)
                if code:
                    self.assertIn('MISSION_FILE', result.stderr)
        self.assertIn('remote', self.doctor('px4-jsbsim', code=1, DOCKER_HOST='ssh://host').stderr)
        service['volumes'][1]['source'] = str(self.work / 'absent')
        self.responses[file] = (0, json.dumps(data))
        self.assertIn('absent', self.doctor('px4-jsbsim', code=1).stderr)
        self.assertFalse((self.work / 'absent').exists())


PUBLICATIONS = ('docker', 'ps', '--format', '{{.Ports}}')


def listeners(*ports):
    return ('ss', '-H', '-lntu', ' or '.join(f'sport = :{port}' for port in ports))


class EndpointTests(DoctorFixture):
    def setUp(self):
        super().setUp()
        self.ss = self.work / 'ss'
        self.ss.write_text(FAKE)
        self.ss.chmod(0o755)
        self.responses[PUBLICATIONS] = (0, '0.0.0.0:5760->5760/tcp, 127.0.0.1:5770->5770/udp')
        self.responses[listeners(5760)] = (0, '')
        self.responses[listeners(5760, 5770, 5780)] = (0, 'tcp LISTEN 0 128 127.0.0.1:5780 0.0.0.0:*')
        self.responses[listeners(19001)] = (0, 'udp UNCONN 0 0 127.0.0.1:19001 0.0.0.0:*')
        for file in ('sitl', 'px4-jsbsim'):
            data = json.loads(self.responses[render(file)][1])
            for i, service in enumerate(data['services'].values()):
                px4 = file == 'px4-jsbsim'
                service['ports'] = [{'host_ip': '192.0.2.10' if px4 else '127.0.0.1',
                                     'published': '19001' if px4 else str(5760 + 10*i),
                                     'protocol': 'udp' if px4 else 'tcp'}]
            self.responses[render(file)] = (0, json.dumps(data))

    def test_single_and_fleet_conflicts(self):
        sentinel = self.work / 'running-test'
        sentinel.write_text('keep running')
        out = self.doctor('ardupilot').stdout
        self.assertIn('127.0.0.1:5760/tcp', out)
        self.assertIn('possible overlap', out)
        self.assertNotIn('5770', out)
        out = self.doctor('ardupilot', '--fleet').stdout
        conflicts = [line for line in out.splitlines() if 'possible overlap' in line]
        self.assertEqual(len(conflicts), 2, out)
        self.assertIn('5760/tcp', conflicts[0])
        self.assertIn('5780/tcp', conflicts[1])
        self.assertIn('5770/tcp', out)
        self.assertNotIn('5770/tcp', str(conflicts))
        self.assertEqual(self.calls.count(PUBLICATIONS), 1)
        self.assertEqual(sentinel.read_text(), 'keep running')

    def test_lan_and_protocol(self):
        self.responses[PUBLICATIONS] = (0, '0.0.0.0:19001->18670/tcp')
        out = self.doctor('px4-jsbsim').stdout
        self.assertIn('192.0.2.10:19001/udp', out)
        self.assertNotIn('possible overlap', out)
        self.responses[PUBLICATIONS] = (0, '0.0.0.0:19000-19003->18000-18003/udp')
        self.assertIn('possible overlap', self.doctor('px4-jsbsim').stdout)

    def test_limited_visibility(self):
        self.responses[PUBLICATIONS] = (1, 'private-value')
        out = self.doctor('ardupilot', DOCKER_HOST='ssh://private-value@host').stdout
        self.assertIn('remote', out)
        self.assertNotIn(listeners(5760), self.calls)
        self.assertIn('publication', out)
        self.ss.unlink()
        out = self.doctor('ardupilot', WSL_DISTRO_NAME='TestUbuntu').stdout
        self.assertIn('Windows', out)
        self.assertIn('socket', out)
        self.assertIn('SKIP  127.0.0.1:5760/tcp', out)
        self.assertNotIn('port is free', out)

    def test_no_active_socket_operations(self):
        from scripts import sitl_ports
        with patch('builtins.print'), patch('socket.socket', side_effect=AssertionError('active socket operation')), \
                patch.object(sitl_ports, 'docker', return_value=''), \
                patch.object(sitl_ports, 'local_listeners', return_value=[]):
            config = {'ports': [{'protocol': 'tcp', 'host_ip': '127.0.0.1', 'published': '5760'}]}
            sitl_ports.check_ports(sitl_doctor.Report(), [config], local=True, wsl=False)
