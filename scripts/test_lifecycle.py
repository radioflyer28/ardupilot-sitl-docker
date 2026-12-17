"""Exercise lifecycle commands from outside a temporary checkout, with no host PATH."""
import hashlib
import json
import shlex
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess

from unittest.mock import patch

from scripts.test_sitl import CommandTests, ROOT


COMMANDS = ('up', 'status', 'logs', 'stop', 'down', 'runs')
LAYOUTS = {
    'ardupilot': 'sitl-copter', 'ardupilot --fleet': 'sitl-fleet',
    'ardupilot-jsbsim': 'sitl-copter-jsbsim',
    'ardupilot-jsbsim --split': 'sitl-ardupilot-jsbsim-split',
    'px4-sih': 'sitl-px4-sih', 'px4-jsbsim': 'sitl-px4-jsbsim',
    'px4-jsbsim --split': 'sitl-px4-jsbsim-split',
}


class Fixture(CommandTests):
    def setUp(self):
        super().setUp()
        self.root = self.work / 'local checkout'
        (self.root / 'scripts').mkdir(parents=True)
        (self.root / 'configs/examples').mkdir(parents=True)
        for pattern in ('sitl', 'scripts/sitl_*.py', 'compose.*yml', 'env.list'):
            for src in ROOT.glob(pattern):
                shutil.copy2(src, self.root / src.relative_to(ROOT))
        for directory in (self.root, self.work):
            (directory / '.env').write_text('COMPOSE_PROJECT_NAME=wrong\n')
        shutil.copyfile(ROOT / 'scripts/lifecycle_fake.py', self.docker)
        self.state = self.work / 'state.json'
        self.retained = self.root / 'artifacts/work/status.json'
        self.retained.parent.mkdir(parents=True)
        self.retained.write_text('keep')
        self.data = dict(containers={}, networks={}, volumes={}, other='running')
        self.env = dict(PATH=str(self.work), TMPDIR=str(self.work), LOG=str(self.log), STATE=str(self.state))

    def cli(self, *args, code=0, **env):
        self.log.write_text('')
        self.state.write_text(json.dumps(self.data))
        result = subprocess.run([self.root / 'sitl', *args], cwd=self.work, env=self.env | env,
                                text=True, capture_output=True, timeout=30)
        self.calls = list(map(json.loads, self.log.read_text().splitlines()))
        self.data = json.loads(self.state.read_text())
        self.assertEqual(self.data['other'], 'running')
        self.assertEqual(self.retained.read_text(), 'keep')
        self.assertNotIn('unexpected', self.data, self.data.get('unexpected'))
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def seed(self, fleet=False):
        project = 'sitl-fleet' if fleet else 'sitl-copter'
        prefix = 'org.sitl.cli.'
        labels = {prefix + 'version': '1', prefix + 'layout': 'fleet' if fleet else 'single',
                  prefix + 'profile': 'ardupilot', prefix + 'project': project,
                  prefix + 'checkout': hashlib.sha256(str(self.root).encode()).hexdigest(),
                  'com.docker.compose.project': project}
        network = project + '_default'
        nid = 'e' * 64
        self.net = dict(Id=nid, Name=network, Containers={}, Labels=labels | {
            prefix + 'role': 'default', 'com.docker.compose.network': 'default'})
        self.data['networks'][network] = self.net
        for n in range(3 if fleet else 1):
            role = f'sitl-{n}'
            key = role + '-runs'
            name = project + '_' + key
            self.data['volumes'][name] = dict(Name=name, Labels=labels | {
                prefix + 'role': key, 'com.docker.compose.volume': key})
            cid = str(n + 1) * 64
            self.item = {'Id': cid, 'Name': '/' + project + '-' + role + '-1',
                         'Config.Labels': labels | {prefix + 'role': role, prefix + 'launch': 'a' * 32,
                                                    'com.docker.compose.service': role},
                         'Mounts': [dict(Type='volume', Name=name, Destination='/home/ardupilot/runs', RW=True)],
                         'HostConfig.NetworkMode': network, 'NetworkSettings.Networks': {network: {'NetworkID': nid}},
                         'NetworkSettings.Ports': {f'{5760 + n * 10}/tcp': [dict(HostIp='127.0.0.1', HostPort=str(5760 + n * 10))]},
                         'State': dict(Status='running', Health=dict(Status='healthy')), 'Image': 'sha256:' + 'd' * 64}
            self.data['containers'][cid] = self.item


class SelectionTests(Fixture):
    def test_isolated(self):
        self.assertEqual(shutil.which('docker', path=self.env['PATH']), str(self.docker))
        self.state.write_text(json.dumps(self.data))
        result = subprocess.run(['docker', 'forbidden'], env=self.env)
        self.assertEqual(result.returncode, 99)
        self.assertEqual(json.loads(self.state.read_text())['unexpected'], ['forbidden'])

    def test_help(self):
        for command in COMMANDS:
            with self.subTest(command=command):
                self.assertIn('--project-name', self.cli(command, '--help'))
                self.assertFalse(self.calls)

    def test_usage(self):
        for line in ('up', 'down unknown', 'runs ardupilot --split', 'logs px4-sih --fleet',
                     'status px4-jsbsim --fleet --split', 'stop ardupilot --force', 'down ardupilot -v',
                     'up ardupilot -p UPPER', 'logs ardupilot --tail 0', 'logs px4-sih --tail 1001'):
            with self.subTest(line=line):
                self.assertIn('usage:', self.cli(*line.split(), code=2))
                self.assertFalse(self.calls)
        self.cli('up', 'ardupilot', code=2, COMPOSE_PROJECT_NAME='')
        self.assertFalse(self.calls)

    def test_targets(self):
        for layout, project in LAYOUTS.items():
            with self.subTest(layout=layout):
                self.assertIn('project: ' + project, self.cli('status', *layout.split(), code=1))
        for flag in ('-p', '--project-name'):
            out = self.cli('status', 'ardupilot', '--fleet', flag, 'mine', code=1, COMPOSE_PROJECT_NAME='office')
            self.assertIn('project: mine', out)
        self.assertIn('project: office', self.cli('status', 'ardupilot', code=1, COMPOSE_PROJECT_NAME='office'))
        self.assertIn('project: sitl-copter ', self.cli('status', 'ardupilot', code=1))


class OwnershipTests(Fixture):
    def refused(self, reason):
        for command in ('up', 'stop', 'down'):
            before = deepcopy(self.data)
            self.assertIn(reason, self.cli(command, 'ardupilot', code=1))
            self.assertEqual(self.data, before)

    def test_direct_stopped_and_retained(self):
        self.seed()
        self.item['State'] = dict(Status='exited')
        self.item['Config.Labels'].pop('org.sitl.cli.version')
        self.refused('ownership')
        self.data['containers'].clear()
        self.data['networks'].clear()
        next(iter(self.data['volumes'].values()))['Labels'] = {}
        self.refused('unverified volume')

    def test_foreign_checkout_and_external_consumers(self):
        self.seed()
        self.net['Labels']['org.sitl.cli.checkout'] = 'foreign'
        self.refused('ownership')
        self.seed()
        self.net['Containers']['b' * 64] = {}
        self.refused('foreign network')
        self.seed()
        self.item.update({'Name': '/other', 'Config.Labels': {}, 'HostConfig.NetworkMode': 'bridge',
                          'NetworkSettings.Networks': {}})
        self.refused('conflicting container')

    def test_duplicate_and_mount_mismatch(self):
        self.seed()
        self.data['containers']['b' * 64] = self.item | {'Id': 'b' * 64}
        self.refused('conflicting container')
        del self.data['containers']['b' * 64]
        self.data['containers']['1' * 64]['Mounts'][0]['RW'] = False
        self.refused('conflicting mounts')

    def test_uncertain(self):
        self.data['switch'] = True
        self.assertIn('endpoint changed', self.cli('down', 'ardupilot', code=1))
        self.data['fail'] = 'list'
        self.refused('container ls failed')
        self.data.pop('fail')
        self.data['containers']['bad'] = {}
        self.refused('invalid container listing')

    def test_partial_fleet(self):
        self.seed(True)
        del self.data['containers']['2' * 64]
        self.assertNotIn('conflict', self.cli('status', 'ardupilot', '--fleet', code=1))
        self.assertIn('ownership', self.cli('down', 'ardupilot', '-p', 'sitl-fleet', code=1))


class ObservationTests(Fixture):
    def test_status(self):
        self.seed(True)
        self.item['NetworkSettings.Ports'] = {'5780/tcp': [dict(HostIp='0.0.0.0', HostPort='6111')]}
        self.assertIn('0.0.0.0:6111/tcp', self.cli('status', 'ardupilot', '--fleet', SITL_PORT='9999'))
        del self.data['containers']['2' * 64]
        self.data['containers']['3' * 64]['State'] = dict(Status='exited')
        out = self.cli('status', 'ardupilot', '--fleet', code=1)
        for token in ('sitl-0: running health=healthy', 'sitl-1: absent', 'sitl-2: exited'):
            self.assertIn(token, out)

    def test_px4(self):
        for split in (False, True):
            self.data = dict(containers={}, networks={}, volumes={}, other='running')
            self.seed()
            profile = 'px4-jsbsim' if split else 'px4-sih'
            args = [profile, '--split'] if split else [profile]
            project = LAYOUTS[' '.join(args)]
            network = project + '_default'
            base = self.item['Config.Labels'] | {'org.sitl.cli.project': project,
                'org.sitl.cli.profile': profile, 'org.sitl.cli.layout': 'split' if split else 'internal',
                'com.docker.compose.project': project}
            def labels(kind, role):
                return base | {'com.docker.compose.' + kind: role, 'org.sitl.cli.role': role}
            self.data['networks'] = {network: self.net | dict(Name=network, Labels=labels('network', 'default'))}
            self.data['volumes'] = {}
            for role in (['px4', 'physics'] if split else ['px4']):
                key = role + '-runs'
                name = project + '_' + key
                self.data['volumes'][name] = dict(Name=name, Labels=labels('volume', key))
            physics = dict(Type='volume', Name=project + '_physics-runs', Destination='/physics', RW=True)
            self.item.update({'Config.Labels': labels('service', 'px4'), 'HostConfig.NetworkMode': network,
                              'NetworkSettings.Networks': {}, 'NetworkSettings.Ports': {
                                  '18670/udp': [dict(HostIp='127.0.0.1', HostPort='12345')]},
                              'Mounts': [dict(Type='volume', Name=project + '_px4-runs', RW=True,
                                              Destination='/home/px4/runs' if split else '/artifacts'),
                                         dict(Type='bind', Source=str(self.root / 'configs/examples'),
                                              Destination='/configs', RW=False)]})
            if split:
                self.item['Mounts'].append(physics | {'RW': False})
                self.data['containers']['2' * 64] = self.item | {'Id': '2' * 64, 'Mounts': [physics],
                    'Config.Labels': labels('service', 'physics'), 'State': dict(Status='running'),
                    'NetworkSettings.Ports': {}}
            out = self.cli('status', *args, PX4_GCS_PORT='9999')
            self.assertIn('127.0.0.1:12345/udp', out)
            if split:
                self.assertIn('physics: running health=unavailable', out)
                self.data['containers']['2' * 64]['State']['Status'] = 'exited'
                self.cli('status', *args, code=1)
            self.data['containers'].clear()
            self.data['networks'].clear()
            out = self.cli('runs', *args)
            self.assertIn('/home/px4/runs' if split else '/artifacts/run', out)
            self.assertEqual(out.count('/physics'), int(split))

    def test_health_required(self):
        self.seed()
        for condition in ('starting', 'unhealthy', None):
            self.data['containers']['1' * 64]['State']['Health'] = {'Status': condition} if condition else {}
            self.assertIn(condition or 'unavailable', self.cli('status', 'ardupilot', code=1))

    def test_logs(self):
        self.assertIn('absent', self.cli('logs', 'ardupilot', code=1))
        self.seed()
        self.item['State'] = dict(Status='exited')
        for flags, count in (([], '80'), (['--tail', '20'], '20')):
            out = self.cli('logs', 'ardupilot', *flags)
            for token in ('--- sitl-0 ---', 'sample stderr', 'sample stdout'):
                self.assertIn(token, out)
            self.assertEqual(self.calls[-1], ['logs', '--tail', count, '1' * 64])
        self.data['fail'] = 'logs'
        self.assertIn('failed', self.cli('logs', 'ardupilot', code=1))
        self.data['containers']['1' * 64]['Config.Labels'] = {}
        self.cli('logs', 'ardupilot', code=1)
        self.assertFalse(any(c[0] == 'logs' for c in self.calls))

    def test_partial_logs(self):
        self.seed(True)
        del self.data['containers']['2' * 64]
        out = self.cli('logs', 'ardupilot', '--fleet', code=1)
        self.assertIn('sitl-1: absent', out)
        self.assertEqual(out.count('sample stdout'), 2)

    def test_runs(self):
        self.assertIn('absent (expected name)', self.cli('runs', 'ardupilot'))
        self.seed(True)
        self.data['containers'].clear()
        self.data['networks'].clear()
        out = self.cli('runs', 'ardupilot', '--fleet')
        for i in range(3):
            self.assertIn(f'container=absent volume=sitl-fleet_sitl-{i}-runs present root=/home/ardupilot/runs', out)
        self.data['fail'] = 'list'
        self.assertNotIn('absent', self.cli('runs', 'ardupilot', '--fleet', code=1))


class LaunchTests(Fixture):
    def test_preflight(self):
        for failure, message in [('features', 'Compose create support'), ('render', 'ownership labels')]:
            self.data['fail'] = failure
            self.assertIn(message, self.cli('up', 'ardupilot', code=1))
            self.assertFalse(self.data['networks'])
        self.data.pop('fail')
        self.assertIn('PX4_SIH_IMAGE', self.cli('up', 'px4-sih', code=1))
        self.assertIn('MISSION_FILE', self.cli('up', 'px4-jsbsim', MISSION_FILE='missing', code=1))
        self.data['missing'] = 'physics:local'
        self.assertIn('missing physics', self.cli('up', 'ardupilot-jsbsim', '--split', code=1))
        (self.root / 'env.list').unlink()
        self.assertIn('env.list', self.cli('up', 'ardupilot', code=1))
        self.assertFalse(self.data['networks'])
        self.assertFalse(list(self.work.rglob('ownership.json')))

    def test_single(self):
        out = self.cli('up', 'ardupilot', COMPOSE_FILE='wrong', COMPOSE_REMOVE_ORPHANS='1')
        self.assertIn('connect one TCP client to 127.0.0.1, port 5760', out)
        self.assertIn('./sitl down ardupilot -p sitl-copter', out)
        self.assertEqual(len(self.data['containers']), 1)
        self.assertEqual(len(self.data['volumes']), 3)
        self.assertFalse(list(self.work.rglob('ownership.json')))
        for name in ('compose.sitl.yml', 'env.list'):
            self.assertEqual((self.root / name).read_bytes(), (ROOT / name).read_bytes())
        self.assertNotIn('sitl-1', self.cli('runs', 'ardupilot'))
        for state in ('running', 'exited'):
            self.data['containers']['1' * 64]['State']['Status'] = state
            self.assertIn('existing deployment', self.cli('up', 'ardupilot', code=1))
            self.assertFalse(any(c[0] in ('compose', 'start') for c in self.calls))

    def test_not_started(self):
        for fail in ('race', 'image', 'partial'):
            self.data = dict(containers={}, networks={}, volumes={}, other='running', fail=fail)
            out = self.cli('up', 'ardupilot', '--fleet', code=1)
            self.assertIn('not starting', out)
            self.assertIn('./sitl logs ardupilot --fleet -p sitl-fleet', out)
            self.assertFalse(any(c[0] == 'start' for c in self.calls))
            self.assertTrue(self.data['containers'])

    def test_start_failure(self):
        for option in (dict(fail='start'), dict(health='unhealthy')):
            self.data = dict(containers={}, networks={}, volumes={}, other='running', **option)
            out = self.cli('up', 'px4-sih', '-p', 'ci', PX4_SIH_IMAGE='trusted:v1', code=1)
            self.assertNotIn('Startup ready', out)
            self.assertIn('./sitl status px4-sih -p ci', out)
            self.assertTrue(self.data['containers'])

    def test_startup_deadline(self):
        from scripts.sitl_project import Engine
        # Expired before a subprocess is attempted; guard the boundary as well.
        with patch('scripts.sitl_project.subprocess.run') as run:
            engine = Engine.__new__(Engine)
            engine.deadline = 0
            with self.assertRaisesRegex(RuntimeError, 'startup timed out'):
                engine.call('start', 'a' * 64)
            run.assert_not_called()

    def test_interruption(self):
        self.data['fail'] = 'interrupt'
        out = self.cli('up', 'ardupilot', code=1)
        self.assertIn('interrupted', out)
        self.assertIn('./sitl down ardupilot -p sitl-copter', out)
        self.assertNotIn('Startup ready', out)
        self.assertTrue(self.data['containers'])

    def test_layouts(self):
        for layout, project in LAYOUTS.items():
            with self.subTest(layout=layout):
                self.data = dict(containers={}, networks={}, volumes={}, other='running')
                out = self.cli('up', *layout.split(), SITL_BIND_ADDRESS='0.0.0.0', PX4_SIH_IMAGE='custom:tag',
                               PX4_GCS_PORT='20001', SITL_PORT='6000')
                self.assertIn('Startup ready', out)
                self.assertIn('reachable Docker host address', out)
                self.assertIn('UDP heartbeats' if layout.startswith('px4') else 'TCP client', out)
                if layout.startswith('ardupilot-jsbsim'):
                    self.assertIn('port 6000', out)
                elif layout.startswith('px4'):
                    self.assertIn('port 20001', out)
                else:
                    for port in ((5760, 5770, 5780) if '--fleet' in layout else (5760,)):
                        self.assertIn(f'port {port}', out)
                self.assertIn(f'./sitl down {layout} -p {project}', out)
                ids = [c[1] for c in self.calls if c[0] == 'start']
                self.assertEqual(ids, ['2'*64, '1'*64] if '--split' in layout else list(self.data['containers']))
                if layout == 'px4-sih':
                    self.assertIn(['image', 'inspect', '--format', '{{.Id}}', '--', 'custom:tag'], self.calls)


class RetireTests(Fixture):
    def changes(self):
        return [a for a in self.calls if a[0] in ('start', 'stop', 'rm', 'compose') or a[:2] == ['network', 'rm']]

    def test_split(self):
        self.cli('up', 'px4-jsbsim', '--split')
        volumes = deepcopy(self.data['volumes'])
        shutil.rmtree(self.root / 'configs')
        self.cli('stop', 'px4-jsbsim', '--split')
        self.assertEqual(self.changes(), [['stop', '--timeout', '20', '1'*64], ['stop', '--timeout', '10', '2'*64]])
        self.assertTrue(self.data['networks'])
        self.assertEqual(self.data['volumes'], volumes)
        self.cli('stop', 'px4-jsbsim', '--split')
        self.assertFalse(self.changes())
        self.assertIn('sample stdout', self.cli('logs', 'px4-jsbsim', '--split'))
        self.cli('down', 'px4-jsbsim', '--split')
        self.assertEqual(self.changes(), [['rm', '1'*64], ['rm', '2'*64], ['network', 'rm', 'f'*64]])
        self.assertEqual(self.data['volumes'], volumes)

    def test_empty_and_repeat(self):
        self.cli('stop', 'px4-sih')
        self.assertFalse(self.changes())
        self.seed()
        volumes = deepcopy(self.data['volumes'])
        self.cli('down', 'ardupilot')
        self.assertEqual(self.changes(), [['stop', '--timeout', '20', '1'*64], ['rm', '1'*64],
                                          ['network', 'rm', 'e'*64]])
        self.cli('down', 'ardupilot')
        self.assertFalse(self.changes())
        self.assertEqual(self.data['volumes'], volumes)
        self.cli('up', 'ardupilot')
        self.assertEqual(self.data['volumes']['sitl-copter_sitl-0-runs'], volumes['sitl-copter_sitl-0-runs'])

    def test_partial_create(self):
        self.data['fail'] = 'partial'
        self.cli('up', 'ardupilot', '--fleet', code=1)
        self.cli('down', 'ardupilot', '--fleet')
        self.assertEqual(self.changes(), [['rm', '1'*64], ['network', 'rm', 'f'*64]])
        self.assertEqual(len(self.data['volumes']), 3)

    def test_fails_closed(self):
        for failure, count in [('stop', 1), ('stuck', 1), ('replace', 1), ('rm', 2), ('attach', 2), ('network', 3)]:
            with self.subTest(failure=failure):
                self.data = dict(containers={}, networks={}, volumes={}, other='running', fail=failure)
                self.seed()
                volumes = deepcopy(self.data['volumes'])
                out = self.cli('down', 'ardupilot', code=1)
                self.assertNotIn('Deployment down.', out)
                self.assertEqual(len(self.changes()), count)
                self.assertEqual(self.data['volumes'], volumes)

    def test_round_trip(self):
        for layout in LAYOUTS:
            with self.subTest(layout=layout):
                self.data = dict(containers={}, networks={}, volumes={}, other='running')
                self.seed()
                unrelated = deepcopy(self.data)
                args = [*layout.split(), '-p', 'trial']
                env = dict(PX4_SIH_IMAGE='selected:v1', COMPOSE_PROJECT_NAME='sitl-copter')
                out = self.cli('up', *args, **env)
                ids = [cid for cid in self.data['containers'] if cid not in unrelated['containers']]
                self.assertEqual(len(ids), 3 if '--fleet' in layout else 2 if '--split' in layout else 1)
                starts = [['start', cid] for cid in (reversed(ids) if '--split' in layout else ids)]
                self.assertEqual([c for c in self.calls if c[0] == 'start'], starts)
                volumes = deepcopy(self.data['volumes'])
                for action in ('status', 'logs'):
                    line, = [line for line in out.splitlines() if line.startswith('./sitl ' + action + ' ')]
                    self.cli(*shlex.split(line)[1:])
                    self.assertFalse(self.changes())
                self.cli('stop', *args)
                self.assertEqual(self.changes(), [['stop', '--timeout', '10' if i and '--split' in layout else '20', cid]
                                                  for i, cid in enumerate(ids)])
                self.cli('down', *args)
                self.assertEqual(self.changes(), [['rm', cid] for cid in ids] + [['network', 'rm', 'f'*64]])
                self.assertEqual(self.data['containers'], unrelated['containers'])
                self.assertEqual(self.data['networks'], unrelated['networks'])
                self.assertIn('container=absent volume=trial_', self.cli('runs', *args))
                self.assertFalse(self.changes())
                self.cli('up', *args, **env)
                self.assertEqual([c for c in self.calls if c[0] == 'start'], starts)
                self.assertEqual(self.data['volumes'], volumes)
                self.assertEqual(self.data['containers']['1'*64], unrelated['containers']['1'*64])
