"""Advisory comparison of published ports. Never open or reserve a socket."""
import re
import subprocess
from typing import NamedTuple

from .sitl_discovery import docker


class Publication(NamedTuple):
    address: str
    first: int
    last: int
    protocol: str

    def overlaps(self, address, port, protocol):
        wildcards = ("*", "0.0.0.0", "::")
        return (self.protocol == protocol and self.first <= port <= self.last
                and (address == self.address or address in wildcards or self.address in wildcards))


def docker_publications():
    # Docker also lists exposed but unpublished ports. Only arrows are mappings.
    text = docker("ps", "--format", "{{.Ports}}")
    result = []
    for item in re.split(r"[,\n]", text):
        if "->" not in item:
            continue
        match = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?->\d+(?:-\d+)?/(\w+)", item.strip())
        if not match:
            raise ValueError("unrecognized publication")
        address, first, last, protocol = match.groups()
        result.append(Publication(address.strip("[]"), int(first), int(last or first), protocol))
    return result


def local_listeners(ports):
    expression = " or ".join(f"sport = :{port}" for port in sorted(ports))
    output = subprocess.run(["ss", "-H", "-lntu", expression], capture_output=True, text=True,
                            check=True, timeout=5).stdout
    result = []
    for line in output.splitlines():
        protocol, _, _, _, endpoint, *_ = line.split()
        address, number = endpoint.rsplit(":", 1)
        result.append(Publication(address.strip("[]"), int(number), int(number), protocol))
    return result


def check_ports(report, configs, local, wsl):
    requested = []
    for config in configs:
        ports = config.get("ports", [])
        if not isinstance(ports, list):
            report.problem("Invalid port list. Check the rendered Compose ports.", required=False)
            continue
        for entry in ports:
            try:
                port = int(entry["published"])
                address = entry.get("host_ip", "0.0.0.0").strip("[]")
                protocol = entry.get("protocol", "tcp")
                if not 1 <= port <= 65535 or protocol not in ("tcp", "udp"):
                    raise ValueError
            except (AttributeError, KeyError, ValueError, TypeError):
                report.problem("Cannot interpret publication. Check the rendered Compose ports.", required=False)
                continue
            requested.append((address, port, protocol))
    if not requested:
        return
    try:
        observed = docker_publications()
        have_evidence = True
    except (RuntimeError, ValueError):
        observed = []
        have_evidence = False
        report.problem("Docker publication visibility limited. Check the selected engine's port listing.",
                       required=False)
    if not local:
        report.problem("Local sockets do not describe a remote endpoint. Check host usage there.", required=False)
    else:
        try:
            observed.extend(local_listeners({port for _, port, _ in requested}))
            have_evidence = True
        except (OSError, ValueError, subprocess.SubprocessError):
            report.problem("Local socket evidence unavailable. Check host listeners separately.", required=False)
        if wsl:
            report.problem("WSL has partial visibility. Check Windows listeners separately.", required=False)
    for address, port, protocol in requested:
        host = f"[{address}]" if ":" in address else address
        label = f"{host}:{port}/{protocol}"
        if not have_evidence:
            report.skip(f"{label}: no host or Docker publication evidence available")
        elif any(item.overlaps(address, port, protocol) for item in observed):
            report.problem(f"{label}: possible overlap. Check existing projects and host listeners.", required=False)
        else:
            report.passed(f"{label}: no overlap in available evidence; availability not guaranteed")
