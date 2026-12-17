"""Static layout and Docker identity for a single CLI-managed Compose project."""
from dataclasses import dataclass
import hashlib
import json
import os
import re
import shlex
import subprocess
import time

from .sitl_discovery import Deployment, ROOT, selection


@dataclass(frozen=True)
class Target:
    profile: str
    layout: str
    project: str
    base: Deployment
    services: tuple[str, ...]

    @classmethod
    def select(cls, args):
        base, services = selection(args.profile, args.split, args.fleet)
        layout = base.layout
        if args.profile == 'ardupilot':
            layout = 'fleet' if args.fleet else 'single'
        defaults = {'single': 'copter', 'fleet': 'fleet'}
        suffix = defaults.get(layout, args.profile)
        if layout == 'split':
            suffix += '-split'
        elif args.profile == 'ardupilot-jsbsim':
            suffix = 'copter-jsbsim'
        return cls(args.profile, layout, args.project_name or 'sitl-' + suffix, base, services)

    def command(self, action):
        flags = ['--' + self.layout] if self.layout in ('split', 'fleet') else []
        return shlex.join(['./sitl', action, self.profile, *flags, '-p', self.project])

    @property
    def network(self):
        return self.project + '_default'

    def key(self, service):
        return ('autopilot' if service == 'sitl' else service) + '-runs'

    @property
    def volumes(self):
        return {self.key(s): f'{self.project}_{self.key(s)}' for s in self.base.services}

    def root(self, service):
        if service == 'physics':
            return '/physics'
        if self.profile == 'px4-sih':
            return '/artifacts/run'
        return '/home/px4/runs' if service == 'px4' else '/home/ardupilot/runs'

    def endpoint(self, service):
        if service == 'px4':
            return 18670, 'udp'
        if self.profile == 'ardupilot':
            return 5760 + 10 * self.base.services.index(service), 'tcp'
        return 5760, 'tcp'

    def mounts(self, service):
        """(type, Compose source key or bind, destination, writable)."""
        dest = '/artifacts' if self.profile == 'px4-sih' else self.root(service)
        yield 'volume', self.key(service), dest, True
        if service == 'px4':
            yield 'bind', str(ROOT / 'configs/examples'), '/configs', False
        if self.layout == 'split' and service != 'physics':
            yield 'volume', 'physics-runs', '/physics', False

    def labels(self, role):
        return {CLI + 'version': '1', CLI + 'project': self.project, CLI + 'role': role,
                CLI + 'profile': self.profile, CLI + 'layout': self.layout,
                CLI + 'checkout': hashlib.sha256(os.fsencode(ROOT)).hexdigest()}


CLI = 'org.sitl.cli.'
COMPOSE = 'com.docker.compose.'
FULL_ID = re.compile('[0-9a-f]{64}')


class Engine:
    """Pin the selected Docker context (or preserve an explicit host override)."""

    def __init__(self):
        self.deadline = None
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('COMPOSE_')}
        self.context = self.call('context', 'show')
        if not re.fullmatch(r'[\w.+-]+', self.context):
            raise RuntimeError('invalid Docker context')
        self.host = self.env.get('DOCKER_HOST') if not self.env.get('DOCKER_CONTEXT') else None
        if not self.host:
            self.env['DOCKER_CONTEXT'] = self.context
        self.endpoint = self.address()

    def address(self):
        value = self.host or self.call('context', 'inspect', '--format', '{{.Endpoints.docker.Host}}')
        if not re.fullmatch(r'[a-z]+://\S+', value):
            raise RuntimeError('unknown Docker endpoint')
        return value

    def call(self, *args, timeout=5, logs=False):
        stage = ' '.join(args[:2])
        if self.deadline is not None:
            timeout = min(timeout, self.deadline - time.monotonic())
            require(timeout > 0, 'startup timed out')
        try:
            result = subprocess.run(['docker', *args], env=self.env, cwd=ROOT, timeout=timeout,
                                    text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT if logs else subprocess.PIPE,
                                    errors='replace' if logs else 'strict')
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f'Docker {stage} timed out') from exc
        if result.returncode:
            if args[:2] == ('image', 'inspect'):
                raise RuntimeError(result.stderr.strip())
            raise RuntimeError(f'Docker {stage} failed; check context, access and resource state')
        return result.stdout.rstrip('\n') if logs else result.stdout.strip()

    def resources(self, kind, project, expected):
        # Standard Compose metadata catches unexpected roles; exact names also
        # catch collisions with unlabelled resources. Don't infer absence on error.
        names = set(self.call(kind, 'ls', '--format', '{{.Name}}').splitlines())
        marked = set(self.call(kind, 'ls', '--filter', f'label={COMPOSE}project={project}',
                               '--format', '{{.Name}}').splitlines())
        require(all(re.fullmatch(r'[\w.:-]+', name) for name in names), f'invalid {kind} listing')
        require(marked <= names and marked <= expected, f'unexpected {kind} in project')
        for name in sorted(names & expected):
            item, = json.loads(self.call(kind, 'inspect', '--', name))
            require(item['Name'] == name, f'{kind} changed')
            yield item

    def containers(self):
        # Include stopped consumers and independently named SDK containers. Never
        # request environment variables, command lines or log streams here.
        ids = self.call('container', 'ls', '--all', '--no-trunc', '--quiet').splitlines()
        require(len(set(ids)) == len(ids) and all(FULL_ID.fullmatch(i) for i in ids), 'invalid container listing')
        fields = ('Id', 'Name', 'Config.Labels', 'Mounts', 'HostConfig.NetworkMode',
                  'NetworkSettings.Networks', 'NetworkSettings.Ports', 'State', 'Image')
        template = '[' + ','.join('{{json .' + field + '}}' for field in fields) + ']'
        for start in range(0, len(ids), 64):
            batch = ids[start:start + 64]
            rows = self.call('container', 'inspect', '--format', template, *batch).splitlines()
            for expected, row in zip(batch, rows, strict=True):
                item = dict(zip(fields, json.loads(row), strict=True))
                require(item['Id'] == expected, 'container changed during inspection')
                yield item


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@dataclass
class Inventory:
    containers: dict
    volumes: set
    network: str | None
    launch: str | None

    @property
    def ids(self):
        return {role: c['Id'] for role, c in self.containers.items()}


def owned(target, labels, kind, role):
    expected = target.labels(role) | {COMPOSE + 'project': target.project, COMPOSE + kind: role}
    require(all(labels.get(k) == v for k, v in expected.items()),
            f'unverified ownership of {kind} {role}; use the original tools or another -p')


def inventory(engine, target):
    require(engine.address() == engine.endpoint, 'Docker endpoint changed')
    result = Inventory({}, set(), None, None)
    names = target.volumes
    for vol in engine.resources('volume', target.project, set(names.values())):
        labels = vol['Labels'] or {}
        key = labels.get(COMPOSE + 'volume')
        require(names.get(key) == vol['Name'], f'unverified volume {vol["Name"]}; use another -p')
        owned(target, labels, 'volume', key)
        result.volumes.add(key)
    attached = set()
    for net in engine.resources('network', target.project, {target.network}):
        owned(target, net['Labels'] or {}, 'network', 'default')
        require(FULL_ID.fullmatch(net['Id']), 'invalid network ID')
        result.network = net['Id']
        require(isinstance(net['Containers'], dict), 'unknown network attachments')
        attached = set(net['Containers'])

    for item in engine.containers():
        labels = item['Config.Labels'] or {}
        mounts = item['Mounts'] or []
        mode = item['HostConfig.NetworkMode']
        networks = item['NetworkSettings.Networks'] or {}
        name = item['Name'].lstrip('/')
        require(isinstance(mode, str) and isinstance(mounts, list) and isinstance(networks, dict),
                'invalid container membership metadata')
        if not (labels.get(COMPOSE + 'project') == target.project or labels.get(CLI + 'project') == target.project
                or any(m.get('Name') in names.values() for m in mounts)
                or mode in (target.network, result.network) or target.network in networks
                or any(name == sep.join((target.project, s, '1'))
                       for s in target.base.services for sep in ('-', '_'))):
            continue
        require(isinstance(item['State'].get('Status'), str), 'unknown container state')
        role = labels.get(COMPOSE + 'service')
        require(role in target.services and role not in result.containers,
                f'conflicting container {item["Id"]}; use original tools or another -p')
        owned(target, labels, 'service', role)
        launch = labels.get(CLI + 'launch', '')
        require(re.fullmatch('[0-9a-f]{32}', launch) and result.launch in (None, launch), 'mixed launches')
        result.launch = launch
        require(result.network and mode == target.network and set(networks) <= {target.network},
                f'{role}: conflicting network')
        for settings in networks.values():
            require(settings.get('NetworkID') in ('', result.network), f'{role}: network replaced')
        expected = [(kind, names.get(key, key), dest, rw) for kind, key, dest, rw in target.mounts(role)]
        actual = [(m['Type'], m['Name'] if m['Type'] == 'volume' else m['Source'], m['Destination'], m['RW'])
                  for m in mounts]
        require(all(isinstance(m['RW'], bool) for m in mounts)
                and sorted(actual) == sorted(expected) and all(key in result.volumes
                for kind, key, _, _ in target.mounts(role) if kind == 'volume'), f'{role}: conflicting mounts')
        result.containers[role] = item
    require(attached <= set(result.ids.values()), 'foreign network attachment')
    return result


def recheck(engine, target, expected):
    current = inventory(engine, target)
    require(current.ids == expected.ids and current.network == expected.network
            and current.volumes == expected.volumes and current.launch == expected.launch,
            'project changed during operation; inspect before retrying')
    return current
