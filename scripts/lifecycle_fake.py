#!/usr/bin/env python3
"""Stateful Docker stand-in copied onto an isolated PATH by test_lifecycle."""
import json
import os
from pathlib import Path
import sys
import signal


IMAGE = 'sha256:' + 'c' * 64
COMPOSE = 'com.docker.compose.'


def render(base, project, overlay):
    px4 = 'px4' in base
    internal = base == 'compose.sitl.yml'
    split = 'split' in base
    sih = base == 'compose.px4-sih.yml'
    roles = ['sitl-0', 'sitl-1', 'sitl-2'] if internal else ['px4' if px4 else 'sitl']
    if split:
        roles.append('physics')
    assert set(overlay['services']) == set(roles)
    overlay['name'] = project
    overlay['networks']['default']['name'] = project + '_default'
    for i, role in enumerate(roles):
        service = overlay['services'][role]
        key = ('autopilot' if role == 'sitl' else role) + '-runs'
        overlay['volumes'][key]['name'] = project + '_' + key
        service['image'] = os.environ['PX4_SIH_IMAGE'] if sih else role + ':local'
        service['environment'] = {'MISSION_FILE': os.getenv('MISSION_FILE')}
        if role == 'px4':
            bind, = service['volumes']
            assert bind['read_only'] and bind['bind']['create_host_path'] is False
            bind['source'] = str(Path(bind['source']).resolve())
        dest = '/artifacts' if sih else '/home/px4/runs' if px4 else '/home/ardupilot/runs'
        if role == 'physics':
            dest = '/physics'
        else:
            target = 18670 if px4 else 5760
            if internal:
                lines = [line for line in Path(base).read_text().splitlines() if line.endswith('/tcp"')]
                port, inner = lines[i].split(':')[-2:]
                target = int(inner.split('/')[0])
            else:
                port = os.getenv('PX4_GCS_PORT', '18570') if px4 else os.getenv('SITL_PORT', '5760')
            service['ports'] = [dict(target=target, protocol='udp' if px4 else 'tcp',
                                     host_ip=os.getenv('SITL_BIND_ADDRESS', '127.0.0.1'), published=port)]
            if split:
                service.setdefault('volumes', []).append(dict(type='volume', source='physics-runs',
                                                              target='/physics', read_only=True))
        service.setdefault('volumes', []).append(dict(type='volume', source=key, target=dest))
    return overlay


def create(state, config, roles):
    project = config['name']
    def labels(kind, role, metadata):
        return metadata['labels'] | {COMPOSE + 'project': project, COMPOSE + kind: role}
    net = config['networks']['default']
    nid = 'f' * 64
    state['networks'][net['name']] = dict(Name=net['name'], Id=nid, Containers={},
                                          Labels=labels('network', 'default', net))
    for key, vol in config['volumes'].items():
        state['volumes'].setdefault(vol['name'], dict(Name=vol['name'], Labels=labels('volume', key, vol)))
    for i, role in enumerate(roles):
        s = config['services'][role]
        cid = str(i + (4 if project == 'trial' else 1)) * 64
        assert cid not in state['containers']
        mounts = []
        for v in s['volumes']:
            m = dict(Destination=v['target'], RW=not v.get('read_only', False), Type=v['type'])
            if v['type'] == 'bind':
                m['Source'] = v['source']
            else:
                m['Name'] = config['volumes'][v['source']]['name']
            mounts.append(m)
        ports = {f'{p["target"]}/{p["protocol"]}': [dict(HostIp=p['host_ip'], HostPort=p['published'])]
                 for p in s.get('ports', [])}
        item = {'Id': cid, 'Name': '/' + project + '-' + role + '-1', 'Mounts': mounts,
                'Config.Labels': labels('service', role, s), 'HostConfig.NetworkMode': net['name'],
                'NetworkSettings.Networks': {net['name']: dict(NetworkID=nid)}, 'NetworkSettings.Ports': ports,
                'State': dict(Status='created'), 'Image': IMAGE}
        state['containers'][cid] = item
        if state.get('fail') == 'race':
            item['Config.Labels']['org.sitl.cli.launch'] = '0' * 32
        if state.get('fail') == 'image':
            item['Image'] = 'sha256:' + 'a' * 64
        if state.get('fail') == 'partial':
            break


def respond(args, state):
    if args == ['compose', 'create', '--help']:
        return '' if state.get('fail') == 'features' else '--pull never --no-recreate --no-build'
    if args[:4] == ['compose', '--env-file', '/dev/null', '-p']:
        assert args[5] == args[7] == '-f' and Path(args[6]).is_file()
        assert not any(k.startswith('COMPOSE_') for k in os.environ)
        path = Path(args[8])
        assert path.is_relative_to(Path(os.environ['TMPDIR']))
        config = render(args[6], args[4], json.loads(path.read_text()))
        if args[9:] == ['config', '--format', 'json']:
            if state.get('fail') == 'render':
                config['networks']['default']['labels'].clear()
            return json.dumps(config)
        assert args[9:14] == ['create', '--no-build', '--pull', 'never', '--no-recreate']
        roles = list(config['services'])
        assert args[14:] == roles or (roles[0] == 'sitl-0' and args[14:] == ['sitl-0'])
        create(state, config, args[14:])
        return ''
    if args[:5] == ['image', 'inspect', '--format', '{{.Id}}', '--'] and len(args) == 6:
        if state.get('missing') == args[5]:
            print('No such image: ' + args[5], file=sys.stderr)
            sys.exit(1)
        return IMAGE
    if args[0] == 'start' and len(args) == 2:
        item = state['containers'][args[1]]
        assert item['State']['Status'] == 'created'
        if state.get('fail') == 'interrupt':
            os.kill(os.getppid(), signal.SIGTERM)
            sys.exit(1)
        if state.get('fail') == 'start':
            sys.exit(1)
        item['State'] = {'Status': 'running'}
        if item['Config.Labels'][COMPOSE + 'service'] != 'physics':
            item['State']['Health'] = {'Status': state.get('health', 'healthy')}
        return args[1]
    if args == ['context', 'show']:
        return 'lab'
    if args == ['context', 'inspect', '--format', '{{.Endpoints.docker.Host}}']:
        endpoint = state.get('endpoint', 'unix:///fake.sock')
        if state.get('switch'):
            state['endpoint'] = 'unix:///changed.sock'
        return endpoint
    if args[0] == 'stop' and args[1] == '--timeout' and len(args) == 4:
        item = state['containers'][args[3]]
        physics = item['Config.Labels'][COMPOSE + 'service'] == 'physics'
        assert args[2] == ('10' if physics else '20') and item['State']['Status'] == 'running'
        if state.get('fail') == 'stop':
            sys.exit(1)
        if state.get('fail') != 'stuck':
            item['State'] = dict(Status='exited')
        if state.get('fail') == 'replace':
            state['containers'].pop(args[3])
            state['containers']['b' * 64] = item | {'Id': 'b' * 64}
        return args[3]
    if args[0] == 'rm' and len(args) == 2:
        assert state['containers'][args[1]]['State']['Status'] in ('exited', 'created')
        if state.get('fail') == 'rm':
            sys.exit(1)
        del state['containers'][args[1]]
        if state.get('fail') == 'attach':
            next(iter(state['networks'].values()))['Containers']['9' * 64] = {}
        return args[1]
    if args[:2] == ['network', 'rm'] and len(args) == 3:
        net, = [n for n in state['networks'].values() if n['Id'] == args[2]]
        assert not net['Containers']
        if state.get('fail') == 'network':
            sys.exit(1)
        del state['networks'][net['Name']]
        return args[2]
    if args[0] in ('network', 'volume'):
        resources = state[args[0] + 's']
        if args[1:] == ['ls', '--format', '{{.Name}}']:
            return '\n'.join(resources)
        if args[1:3] == ['ls', '--filter'] and args[4:] == ['--format', '{{.Name}}']:
            prefix = 'label=com.docker.compose.project='
            assert args[3].startswith(prefix)
            return '\n'.join(k for k, v in resources.items()
                             if v['Labels'].get('com.docker.compose.project') == args[3][len(prefix):])
        if args[1:3] == ['inspect', '--'] and len(args) == 4:
            return json.dumps([resources[args[3]]])
    items = state['containers']
    if args == ['container', 'ls', '--all', '--no-trunc', '--quiet']:
        if state.get('fail') == 'list':
            sys.exit(1)
        return '\n'.join(items)
    if args[:3] == ['container', 'inspect', '--format']:
        fields = ['Id', 'Name', 'Config.Labels', 'Mounts', 'HostConfig.NetworkMode',
                  'NetworkSettings.Networks', 'NetworkSettings.Ports', 'State', 'Image']
        assert args[3] == '[' + ','.join('{{json .' + k + '}}' for k in fields) + ']'
        return '\n'.join(json.dumps([items[i][k] for k in fields]) for i in args[4:])
    if args[:2] == ['logs', '--tail'] and len(args) == 4:
        assert 1 <= int(args[2]) <= 1000 and args[3] in items
        if state.get('fail') == 'logs':
            sys.exit(1)
        print('sample stderr', file=sys.stderr)
        return 'sample stdout'
    raise AssertionError(args)


if __name__ == '__main__':
    args = sys.argv[1:]
    path = Path(os.environ['STATE'])
    state = json.loads(path.read_text())
    with open(os.environ['LOG'], 'a') as stream:
        print(json.dumps(args), file=stream)
    try:
        print(respond(args, state))
    except (AssertionError, KeyError, IndexError, ValueError, TypeError):
        state['unexpected'] = args
        sys.exit(99)
    finally:
        path.write_text(json.dumps(state))
