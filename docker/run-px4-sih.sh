#!/usr/bin/env bash
set -euo pipefail

build_target="${PX4_BUILD_TARGET:-px4_sitl_sih}"
build_dir="${PX4_BUILD_DIR:-${build_target}}"
px4_root="${PX4_ROOT:-${HOME}/PX4-Autopilot}"
build_path="${px4_root}/build/${build_dir}"
instance="${INSTANCE:-0}"
if ! [[ "$instance" =~ ^[0-9]+$ ]] || [ "$instance" -gt 254 ]; then
    printf 'run-px4-sih.sh: INSTANCE must be between 0 and 254\n' >&2
    exit 1
fi
# The wrapper owns instance and working-directory selection.
for arg in "$@"; do
    case "$arg" in
        -i*|-w*|-d*)
            printf 'run-px4-sih.sh: use env configuration instead of %s\n' "$arg" >&2
            exit 1 ;;
    esac
done
model="${MODEL:-${PX4_SIM_MODEL:-sihsim_quadx}}"
if [ "${DYNAMICS_BACKEND:-internal}" = "jsbsim" ]; then
    model="${MODEL:-${PX4_SIM_MODEL:-jsbsim_quadrotor_x}}"
fi

if [ ! -x "${build_path}/bin/px4" ]; then
    printf 'run-px4-sih.sh: missing PX4 binary: %s\n' "${build_path}/bin/px4" >&2
    exit 1
fi

if [ ! -d "${build_path}/etc" ]; then
    printf 'run-px4-sih.sh: missing PX4 runtime etc directory: %s\n' "${build_path}/etc" >&2
    exit 1
fi

export PX4_SIM_MODEL="${model}"
export PX4_HOME_LAT="${PX4_HOME_LAT:-${LAT:-}}"
export PX4_HOME_LON="${PX4_HOME_LON:-${LON:-}}"
export PX4_HOME_ALT="${PX4_HOME_ALT:-${ALT:-}}"
export PX4_SIM_SPEED_FACTOR="${PX4_SIM_SPEED_FACTOR:-${SPEEDUP:-1}}"

if [ -n "${SYSID:-}" ]; then
    export PX4_PARAM_MAV_SYS_ID="${PX4_PARAM_MAV_SYS_ID:-${SYSID}}"
fi

if [ -n "${PX4_PARAM_MAV_SYS_ID:-}" ]; then
    if ! [[ "$PX4_PARAM_MAV_SYS_ID" =~ ^[0-9]+$ ]] || [ "$PX4_PARAM_MAV_SYS_ID" -lt 1 ] || [ "$PX4_PARAM_MAV_SYS_ID" -gt 255 ]; then
        printf 'run-px4-sih.sh: SYSID/PX4_PARAM_MAV_SYS_ID must be between 1 and 255\n' >&2
        exit 1
    fi
fi
helper_dir="$(dirname "$(readlink -f "$0")")"
export PX4_RUNTIME_ETC="$(realpath "${build_path}/etc")"
export PATH="${helper_dir}:${PATH}"

if [ -n "${PX4_RUN_DIR:-}" ]; then
    run_dir="${PX4_RUN_DIR}"
elif [ -n "${ARTIFACTS_DIR:-}" ]; then
    run_dir="${ARTIFACTS_DIR}/instance_${instance}"
else
    run_dir="/tmp/px4-sih/instance_${instance}"
fi

if [ "${1:-}" = "--healthcheck" ]; then
    exec python3 "${helper_dir}/px4_supervisor.py" --root "${run_dir}" --healthcheck
fi

validation_args=()
if [ "${1:-}" = "--validate" ]; then
    validation_args=(--validate)
    shift
fi
exec python3 "${helper_dir}/px4_supervisor.py" \
    --root "${run_dir}" --state "${SITL_STATE:-fresh}" \
    --stop-timeout "${SITL_STOP_TIMEOUT:-10}" "${validation_args[@]}" -- \
    "${build_path}/bin/px4" -i "${instance}" -d "${build_path}/etc" "$@"
