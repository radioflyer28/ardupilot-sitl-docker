# SITL Docker images

Run ArduPilot or PX4 **Software-in-the-Loop (SITL)** on a workstation. Each
vehicle runs in its own container. Build or load the firmware image once, then
change runtime settings without recompiling.

| Choose a simulation | Start here | Host connection |
| --- | --- | --- |
| One ArduCopter with built-in physics | [Quick start](#quick-start-arducopter) | TCP 5760 |
| Three independent ArduCopters | [Multiple vehicles](#multiple-vehicles) | TCP 5760, 5770, 5780 |
| PX4 with built-in SIH physics | [PX4 SIH](#px4-sih) | UDP 18570 |
| ArduCopter or PX4 with experimental JSBSim physics | [JSBSim](#jsbsim) | Same port as the corresponding single vehicle |

## Before you start

Use Bash from the repository root on Linux or in WSL2. You need Docker with
Linux containers, Buildx and Compose with `up --wait` support. The first build
needs network access and several GB of free space. No local firmware checkout
is required.

```bash
docker version
docker buildx inspect
docker compose version
```

Check that `docker version` shows **both Client and Server**. On Windows, start
Docker Desktop and enable **Settings → Resources → WSL Integration** for the
specific distro you use. The WSL2 engine setting alone isn't enough.

**Upgrading with retained runs?** Each base Compose file now has its own default
project instead of using the directory name. [Check your previous project](#reuse-an-existing-compose-project)
before starting. Existing `-p` commands still select the same volumes.

## Quick start: ArduCopter

### 1. Build or load the base image

Skip the build if you already have `ardupilot-sitl:copter-4.6.3` locally.
`IMAGE_OUTPUT=local` loads it into Docker without creating an archive.

```bash
IMAGE_OUTPUT=local scripts/build-release-image.sh copter 4.6.3
```

If you have a release archive instead, load it with host `zstd`:

```bash
zstd -dc dist/images/ardupilot-sitl-copter-4.6.3.docker.tar.zst | docker load
```

Check the image and its configuration without starting a vehicle:

```bash
docker image inspect ardupilot-sitl:copter-4.6.3 --format '{{.Id}}'
docker run --rm --pull=never --env-file env.list ardupilot-sitl:copter-4.6.3 --validate
```

### 2. Start one vehicle and wait for health

```bash
docker compose -p sitl-copter -f compose.sitl.yml up -d --wait --pull never sitl-0
docker compose -p sitl-copter -f compose.sitl.yml ps
```

Wait for `healthy` **before connecting**. Startup temporarily uses the single
TCP connection to check the expected vehicle heartbeat and complete any requested
plan uploads. Healthy does not mean GPS, estimation, arming or user scripts are ready.

### 3. Connect a ground station

In Mission Planner, select **TCP**, host **127.0.0.1**, port **5760**.
Alternatively, if MAVProxy is installed on the host:

```bash
mavproxy.py --master=tcp:127.0.0.1:5760
```

Use one direct client at a time. For multiple clients, use MAVProxy as the
single TCP client and forward its outputs to the others.

### 4. Inspect and stop

```bash
docker compose -p sitl-copter -f compose.sitl.yml logs --tail 80 sitl-0
docker compose -p sitl-copter -f compose.sitl.yml exec sitl-0 cat /home/ardupilot/runs/status.json
```

Disconnect the client, then stop the project. This keeps the named run volume:

```bash
docker compose -p sitl-copter -f compose.sitl.yml down
```

**Stop before switching examples.** They reuse host ports. Keep the same `-p`
(project name) and ordered `-f` files for every command on a run. Use distinct
`-p` values for independent runs of the same file, even across checkouts on one
Docker engine. The single-vehicle and fleet examples do this explicitly.

## Other runtimes

### Other ArduPilot vehicles

New single-target builds select the built vehicle (`copter`, `plane`, `rover`
or `sub`) and its packaged default frame. Check `--print-effective-config`,
not the image's environment. Standard multi-target builds still use Copter/quad.

```bash
IMAGE_OUTPUT=local scripts/build-release-image.sh plane 4.6.3
docker run --rm --pull=never ardupilot-sitl:plane-4.6.3 --print-effective-config
```

`env.list` and the fleet example explicitly select Copter/quad. Omit both
`VEHICLE` and `FRAME` to use image defaults. For older Plane images or to
override `env.list`, append `--vehicle ArduPlane --frame plane --validate`
after the image name instead. Use separate run storage for different vehicles.

### Multiple vehicles

Use the same Copter image as the quick start. Omitting `sitl-0` starts all
three services, each with its own volume. Connect only after `--wait` succeeds.

```bash
docker compose -p sitl-fleet -f compose.sitl.yml up -d --wait --pull never
docker compose -p sitl-fleet -f compose.sitl.yml ps
```

| Service | `INSTANCE` | `SYSID` | Host TCP port |
| --- | ---: | ---: | ---: |
| `sitl-0` | 0 | 1 | 5760 |
| `sitl-1` | 1 | 2 | 5770 |
| `sitl-2` | 2 | 3 | 5780 |

```bash
docker compose -p sitl-fleet -f compose.sitl.yml down
```

### PX4 SIH

Build a PX4 v1.16.0 image with the managed UDP relay. Keep `PX4_SIH_IMAGE`
exported in the shell for **all** Compose commands, including `down`.

```bash
IMAGE_OUTPUT=local scripts/build-px4-sih-image.sh sihsim_quadx v1.16.0
export PX4_SIH_IMAGE=px4-sih:sihsim-quadx-v1.16.0
docker compose -p sitl-px4-sih -f compose.px4-sih.yml up -d --wait --pull never
```

Use a client that **sends** heartbeats to `127.0.0.1:18570`. This relay does
not support passive UDP discovery. For example, with host MAVProxy:

```bash
mavproxy.py --master=udpout:127.0.0.1:18570
```

After closing the client:

```bash
docker compose -p sitl-px4-sih -f compose.px4-sih.yml down
```

`PX4_GCS_PORT` changes the host port. Rebuilt SIH images default to the model
passed to the release script. Set `MODEL` to override it or when using older
images or Compose files. See [PX4 SIH notes](docs/PX4_SIH.md#runtime-contract)
for precedence and release limits. PX4 does not use `env.list`.

### JSBSim

These experimental quad-X examples run the autopilot and physics together in
one container. They require a **fresh** start, instance 0 and speed 1. The
`qualify-*` tags below are local names, not downloads or immutable versions.
Use a builder that sees the local Docker image store (normally the `docker` driver).

**ArduCopter:** [build or load the Copter base first](#1-build-or-load-the-base-image).
The read-only check verifies the engine, active `docker` builder and exact base
image. If it fails, fix the reported prerequisite before building.

```bash
base=ardupilot-sitl:copter-4.6.3
scripts/check-jsbsim-base.sh ardupilot-jsbsim "$base" && \
docker buildx build --target combined --load -f Dockerfile.jsbsim \
  --build-arg "ARDUPILOT_IMAGE=$base" \
  -t ardupilot-sitl:qualify-4.6.3-jsbsim-local . && \
docker compose -p sitl-copter-jsbsim -f compose.jsbsim.yml up -d --wait --pull never
```

Connect over TCP as in the quick start. When finished:

```bash
docker compose -p sitl-copter-jsbsim -f compose.jsbsim.yml down
```

**PX4:** use the [PX4 SIH base built above](#px4-sih), not the Dockerfile's
historical qualification tag.

```bash
base=px4-sih:sihsim-quadx-v1.16.0
scripts/check-jsbsim-base.sh px4-jsbsim "$base" && \
docker buildx build --target combined --load -f Dockerfile.px4-jsbsim \
  --build-arg "PX4_IMAGE=$base" \
  -t px4-jsbsim:qualify-v1.16.0-local . && \
docker compose -p sitl-px4-jsbsim -f compose.px4-jsbsim.yml up -d --wait --pull never
```

Connect using the same UDP client as PX4 SIH. When finished:

```bash
docker compose -p sitl-px4-jsbsim -f compose.px4-jsbsim.yml down
```

For read-only model catalogs, Windows Mission Planner, or separate physics
containers, see the [ArduCopter guide](docs/ARDUCOPTER_JSBSIM.md) and
[PX4 guide](docs/PX4_JSBSIM.md). Use a separate `-p` name for each split
project too. Stop both processes before changing models or backends.

## Configure a run and keep its files

Compose stores state in named volumes. For an ArduPilot run with files directly
on the host, stop the quick start first, then use this standalone example:

```bash
mkdir -p artifacts/copter
docker run --rm --pull=never --name sitl-example --stop-timeout 20 \
  --env-file env.list -p 127.0.0.1:5760:5760/tcp \
  -v "$PWD/configs/frames/arducopter-quad:/configs:ro" \
  -v "$PWD/artifacts/copter:/home/ardupilot/runs" \
  -e SITL_RUN_DIR=/home/ardupilot/runs \
  ardupilot-sitl:copter-4.6.3
```

Wait for `run-sitl: ready` before connecting. Use `docker stop sitl-example`
from another terminal to stop. To preview settings instead of starting, append
`--print-effective-config` after the image name. For JSBSim, check `resolution`
for generated settings and values deferred until launch. PX4 JSBSim reports
these in `--validate`. Compare with `effective-config.json` after startup.

- **Inputs:** mount one [configuration bundle](configs/README.md) read-only at
  `/configs`. ArduPilot discovers `vehicleinfo.json` there. Parameter order is
  native defaults → bundle → `PARAM_FILES` (JSON array) → `PARAM_FILE` → repeated
  `--add-param-file`. Later values win; JSBSim enforces a final physics layer.
- **Overrides:** use `-e` after `--env-file` for `docker run`. ArduPilot CLI
  scalar options override environment settings. See [env.list](env.list) and
  `docker run --rm ardupilot-sitl:copter-4.6.3 --help`. Set both `VEHICLE` and
  `FRAME` for non-Copter builds. `INSTANCE` alone does not change ArduPilot `SYSID`.
- **Storage:** use an empty or runner-owned directory writable by the image user
  (normally UID 1000). Keep inputs outside it. `fresh` archives the old `work/`
  under `history/`; `SITL_STATE=resume` reuses saved internal vehicle state, not
  an airborne snapshot. For `compose.sitl.yml`, set it in a service override.
- **Logs:** look in `artifacts/copter/work/logs/` for ArduPilot `.BIN` files.
  Direct TCP mode does not produce a MAVProxy `.tlog`; the client records it.
  Save `effective-config.json` and `status.json` before restarting if needed.
  History grows until you remove it. `docker compose down -v` deletes project volumes.

## Reuse an existing Compose project

1. Identify the old project with `docker compose ls -a`. For retained volumes,
   use `docker volume ls` and `docker volume inspect VOLUME` to check Compose
   labels. Record the original files, environment and volume names. Labels alone
   cannot tell which profile wrote a shared volume. If unsure, leave it untouched
   and choose an unused `-p` name.
2. With the original environment and files, check the resolved names, then stop
   the matching deployment without deleting volumes. For example, for SIH with
   `PX4_SIH_IMAGE` set and an old project named `lab`:

   ```bash
   docker compose -p lab -f compose.px4-sih.yml config --format json
   # Only after confirming that lab_px4-runs belongs to this SIH deployment:
   docker compose -p lab -f compose.px4-sih.yml down
   ```

3. To reuse verified storage, keep `-p lab` and the same files on every command.
   To switch to defaults, check `config` without `-p` first: a default project
   may already exist. `-p` overrides `COMPOSE_PROJECT_NAME` (shell or `.env`),
   which overrides the file default. Sharing an override can recreate collisions.
   No data moves automatically. Reusing a volume does not select `resume`;
   JSBSim only supports fresh starts.
4. To roll back, run `down` for the new project with its matching files, restore
   the previous files and select the old project explicitly. Keep both sets of
   volumes; their histories are not merged.

## Troubleshooting

| Symptom | Check first |
| --- | --- |
| Missing `/var/run/docker.sock` or Docker command in WSL | Check `docker version` in the same distro and enable its Docker Desktop integration. |
| `pull access denied` for `library/ardupilot-sitl` or `library/px4-sih` | Check the exact **base** tag with `docker image inspect`, then `docker context show` and `docker buildx inspect`. Build or load the base in the same engine before retrying. |
| JSBSim support unavailable | Use the combined image for local physics or the derived autopilot image for split deployments. Check `JSBSIM_PYTHON` for local runs. |
| Port in use or no connection | Stop the previous project. Check `ps` and `logs` with the same `-p` and `-f`. Wait for health, then check TCP vs UDP and whether another client owns the TCP connection. |
| `refusing unowned nonempty run directory` | Keep the existing data. Select a new project name or empty writable directory rather than deleting the volume. |
| A LAN client cannot connect | Compose publishes to localhost by default. Set `SITL_BIND_ADDRESS` in the host shell to the workstation's LAN IP before `up`, not in `env.list`. Use `0.0.0.0` only if all interfaces are intended. |

## Further reading

- [Build scripts](scripts/) — `IMAGE_OUTPUT=local`, `archive` (default, needs `zstd`) or `registry` (set `IMAGE_REPO`).
- [Configuration examples](configs/README.md) — frame bundles, Lua and startup plans.
- [Runtime qualification](docs/RUNTIME_QUALIFICATION.md) — exact images, tested versions and limitations.
- [Design](docs/DESIGN.md) · [Host checks](.github/workflows/checks.yml) · [Changelog](docs/CHANGELOG.md) · [Backlog](docs/FUTURE_WORK.md)
