"""Stage one Compose deployment without starting or replacing existing services."""
import ipaddress
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from .sitl_discovery import ROOT, local_image, unconfigured
from .sitl_doctor import Report, check_px4_inputs
from .sitl_project import CLI, inventory, recheck, require


def override(target, launch):
    services = {s: {'labels': target.labels(s) | {CLI + 'launch': launch}} for s in target.base.services}
    if 'px4' in services:
        services['px4']['volumes'] = [dict(type='bind', source='./configs/examples', target='/configs',
                                           read_only=True, bind={'create_host_path': False})]
    return {'services': services, 'networks': {'default': {'labels': target.labels('default')}},
            'volumes': {k: {'labels': target.labels(k)} for k in target.volumes}}


def check_config(target, config, overlay, local):
    require(config['name'] == target.project, 'unexpected Compose project')
    for section, expected in overlay.items():
        require(config[section].keys() == expected.keys(), f'unexpected Compose {section}')
        for role, metadata in expected.items():
            item = config[section][role]
            require(metadata['labels'].items() <= item['labels'].items() and not item.get('external'),
                    f'{role}: missing ownership labels or external resource')
    require(config['networks']['default']['name'] == target.network, 'unexpected network name')
    require({k: v['name'] for k, v in config['volumes'].items()} == target.volumes, 'unexpected volume names')
    for role in target.services:
        service = config['services'][role]
        require(not any(k in service for k in ('build', 'container_name', 'scale', 'deploy', 'network_mode')),
                f'{role}: unexpected service options')
        mounts = [(m['type'], m['source'], m['target'], not m.get('read_only', False)) for m in service['volumes']]
        require(sorted(mounts) == sorted(target.mounts(role)), f'{role}: unexpected mounts')
        if role == 'px4':
            require(not any(m.get('bind', {}).get('create_host_path') for m in service['volumes']),
                    'unsafe /configs bind; check Compose version')
            report = Report()
            check_px4_inputs(report, service, local)
            require(not report.failures, 'check PX4 inputs before starting')
        if role == 'physics':
            require(not service.get('ports'), 'unexpected physics publication')
            continue
        port, = service['ports']
        expected = target.endpoint(role)
        require((int(port['target']), port['protocol']) == expected and 1 <= int(port['published']) <= 65535,
                f'{role}: unexpected port mapping')
        address = ipaddress.ip_address(os.getenv('SITL_BIND_ADDRESS') or '127.0.0.1')
        require(ipaddress.ip_address(port['host_ip']) == address, f'{role}: unexpected host address')


def preflight(engine, target, compose, overlay):
    require(not unconfigured(target.profile), 'export PX4_SIH_IMAGE before startup')
    if target.profile == 'ardupilot':
        path = ROOT / 'env.list'
        require(path.is_file() and os.access(path, os.R_OK), 'check readable env.list')
    help_text = engine.call('compose', 'create', '--help')
    require(all(flag in help_text for flag in ('--no-build', '--no-recreate', '--pull', 'never')),
            'check Compose create support for --no-build --no-recreate --pull never')
    config = json.loads(engine.call(*compose, 'config', '--format', 'json'))
    check_config(target, config, overlay, engine.endpoint.startswith('unix:///'))
    images = {}
    for role in target.services:
        ref = config['services'][role]['image']
        require(isinstance(ref, str) and bool(ref.strip()), f'{role}: invalid image reference')
        images[role] = local_image(ref, run=engine.call)
        require(images[role], f'{role}: missing {ref}; build or load the selected image first')
    return images


def create(engine, target, before):
    require(not before.containers and not before.network,
            f'existing deployment; inspect with {target.command("status")} and explicitly use {target.command("down")}')
    launch = uuid.uuid4().hex
    overlay = override(target, launch)
    with TemporaryDirectory(prefix='sitl-') as tmp:
        path = Path(tmp) / 'ownership.json'
        path.write_text(json.dumps(overlay))
        compose = ['compose', '--env-file', os.devnull, '-p', target.project, '-f', target.base.file, '-f', str(path)]
        images = preflight(engine, target, compose, overlay)
        recheck(engine, target, before)
        print(f'Creating {target.project}: {", ".join(target.services)}', flush=True)
        engine.call(*compose, 'create', '--no-build', '--pull', 'never', '--no-recreate', *target.services, timeout=60)
    created = inventory(engine, target)
    require(created.launch == launch and set(created.containers) == set(target.services),
            'partial or conflicting creation; not starting')
    for role, item in created.containers.items():
        require(item['Image'] == images[role] and item['State']['Status'] == 'created',
                f'{role}: image or state changed; not starting')
    return created
