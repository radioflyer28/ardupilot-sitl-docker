"""Host operations on explicitly selected CLI deployments."""
from dataclasses import replace
import ipaddress
import signal
import sys
import time

from .sitl_project import Engine, Target, inventory, recheck, require


def publications(target, service, item):
    if service == 'physics':
        return
    port, protocol = target.endpoint(service)
    ports = item['NetworkSettings.Ports'] or {}
    for binding in ports.get(f'{port}/{protocol}') or []:
        address = ipaddress.ip_address(binding['HostIp'])
        number = int(binding['HostPort'])
        if not 1 <= number <= 65535:
            raise ValueError('bad published port')
        yield protocol, address, number


def status(target, current, *, display=True):
    """Return ready, waiting or failed. Running alone is enough only for physics."""
    result = 'ready'
    for service in target.services:
        item = current.containers.get(service)
        state = item['State'] if item else {}
        condition = state.get('Status', 'unknown' if item else 'absent')
        health = (state.get('Health') or {}).get('Status', 'unavailable')
        bindings = []
        if item:
            for protocol, address, number in publications(target, service, item):
                host = f'[{address}]' if address.version == 6 else str(address)
                bindings.append(f'{host}:{number}/{protocol}')
        if display:
            print(f'{service}: {condition} health={health} ports={", ".join(bindings) or "none"}')
        if condition != 'running':
            result = 'failed'
        elif service != 'physics' and health != 'healthy':
            if health == 'starting' and result != 'failed':
                result = 'waiting'
            else:
                result = 'failed'
    return result


def show_logs(engine, target, current, tail):
    incomplete = False
    for service in target.services:
        if service not in current.containers:
            print(f'{service}: absent')
            incomplete = True
            continue
        print(f'--- {service} ---')
        try:
            print(engine.call('logs', '--tail', str(tail), current.ids[service], logs=True))
        except RuntimeError as exc:
            print(f'{service}: {exc}', file=sys.stderr)
            incomplete = True
    return int(incomplete)


def runs(target, current):
    for service in target.services:
        key = target.key(service)
        state = 'present' if key in current.volumes else 'absent (expected name)'
        container = 'present' if service in current.containers else 'absent'
        print(f'{service}: container={container} volume={target.volumes[key]} {state} root={target.root(service)}')
    print('Storage metadata only; no history or resume state verified.')
    return 0


def connections(target, current):
    lines = []
    for service in target.services:
        if service == 'physics':
            continue
        mappings = list(publications(target, service, current.containers[service]))
        require(mappings, f'{service}: published endpoint unavailable')
        for _, address, port in mappings:
            host = 'a reachable Docker host address' if address.is_unspecified else str(address)
            hint = 'send UDP heartbeats to' if service == 'px4' else 'connect one TCP client to'
            lines.append(f'{service}: {hint} {host}, port {port}')
    print('Startup ready (not flight readiness).', *lines, sep='\n')


def start(engine, target, before):
    from .sitl_launch import create
    engine.deadline = time.monotonic() + 180
    created = create(engine, target, before)
    for service in sorted(target.services, key=lambda name: name != 'physics'):
        current = recheck(engine, target, created)
        require(current.containers[service]['State']['Status'] == 'created', f'{service}: state changed')
        print(f'Starting {service}', flush=True)
        engine.call('start', created.ids[service], timeout=30)
        print(f'Start requested: {service} ({created.ids[service][:12]})')
    while True:
        current = recheck(engine, target, created)
        readiness = status(target, current, display=False)
        if readiness != 'waiting':
            status(target, current)
            require(readiness == 'ready', 'startup failed; check health and service logs')
            connections(target, current)
            return 0
        time.sleep(1)


def retire(engine, target, current, *, remove):
    """Perform at most one mutation per verified snapshot. Never resolve an ID by name."""
    stopped = {'created', 'exited'}
    current = recheck(engine, target, current)
    for service in target.services:  # Catalog order: vehicle before physics.
        if service not in current.containers:
            continue
        state = current.containers[service]['State']['Status']
        if state in stopped:
            continue
        require(state == 'running', f'{service}: cannot safely stop state {state}')
        grace = '10' if service == 'physics' else '20'
        cid = current.ids[service]
        print(f'Stopping {service} ({cid[:12]})', flush=True)
        engine.call('stop', '--timeout', grace, cid, timeout=int(grace) + 10)
        current = recheck(engine, target, current)
        require(current.containers[service]['State']['Status'] in stopped, f'{service}: stop not confirmed')
        print(f'Stopped {service}')
    require(all(item['State']['Status'] in stopped for item in current.containers.values()),
            'services still active after shutdown')
    if remove:
        for service in target.services:
            if service not in current.containers:
                continue
            remaining = current.containers.copy()
            cid = remaining.pop(service)['Id']
            require(current.containers[service]['State']['Status'] in stopped, f'{service}: no longer stopped')
            print(f'Removing {service} ({cid[:12]})', flush=True)
            engine.call('rm', cid, timeout=15)
            current = recheck(engine, target, replace(current, containers=remaining,
                                                       launch=current.launch if remaining else None))
            print(f'Removed {service}')
        if current.network:
            print(f'Removing unused network {target.network} ({current.network[:12]})', flush=True)
            engine.call('network', 'rm', current.network, timeout=15)
            recheck(engine, target, replace(current, network=None))
    print('Deployment down.' if remove else 'Deployment stopped.', 'Named volumes retained.')
    return 0


def lifecycle_command(args):
    target = Target.select(args)
    previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        engine = Engine()
        print(f'Context: {engine.context}  project: {target.project}  {target.profile} / {target.layout}', flush=True)
        current = inventory(engine, target)
        if args.command == 'status':
            return int(status(target, current) != 'ready')
        if args.command == 'logs':
            return show_logs(engine, target, current, args.tail)
        if args.command == 'runs':
            return runs(target, current)
        if args.command == 'up':
            return start(engine, target, current)
        return retire(engine, target, current, remove=args.command == 'down')
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        print(f'{args.command} {target.project}: incomplete or invalid Docker metadata', file=sys.stderr)
        return 1
    except (OSError, RuntimeError, KeyboardInterrupt) as exc:
        print(f'{args.command} {target.project}: {str(exc) or "interrupted"}', file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, previous)
        if args.command == 'up':
            print('Any created resources are retained. Inspect or retire explicitly:',
                  *(target.command(k) for k in ('status', 'logs', 'down')), sep='\n')
