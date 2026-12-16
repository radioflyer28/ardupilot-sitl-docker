#!/usr/bin/env bash
# Inspect the active Docker environment without bootstrapping or building.
set -euo pipefail

if [[ $# != 2 || ! $1 =~ ^(ardupilot|px4)-jsbsim$ || ! $2 =~ ^[^[:space:]-][^[:space:]]*$ ]]; then
    echo 'Usage: scripts/check-jsbsim-base.sh <ardupilot-jsbsim|px4-jsbsim> <base-image>' >&2
    exit 2
fi
profile=$1
image=$2
context=unknown
builder=unknown

fail() {
    printf 'ERROR: %s\nProfile: %s  Base: %s  Context: %s  Builder: %s\n' \
        "$1" "$profile" "$image" "$context" "$builder" >&2
    exit 1
}

command -v docker >/dev/null || fail 'Docker CLI not found. Check PATH and Docker installation.'
context=$(docker context show) || fail 'Cannot determine Docker context.'
[[ -n $context ]] || fail 'Empty Docker context.'
versions=$(docker version --format '{{.Client.Version}} {{.Server.Version}}') || \
    fail 'Cannot reach Docker server. Check the active context and engine connection.'
[[ $versions =~ ^[0-9][^[:space:]]*\ [0-9] ]] || fail 'Cannot verify Docker client and server versions.'
docker buildx version >/dev/null || fail 'Docker Buildx is unavailable.'
info=$(docker buildx inspect) || fail 'Cannot inspect the selected Buildx builder.'

# Some Buildx releases have no inspect --format. Only certify a single
# docker-driver node tied to this context, not arbitrary remote stores.
driver=unknown
endpoints=()
statuses=()
while read -r key value; do
    case "$key" in
        Name:) if [[ $builder == unknown ]]; then builder=$value; fi ;;
        Driver:) driver=$value ;;
        Endpoint:) endpoints+=("$value") ;;
        Status:) statuses+=("$value") ;;
    esac
done <<< "$info"
[[ $builder != unknown && $driver == docker ]] || \
    fail "Cannot verify local builder (driver: $driver). Use a docker-driver builder for local bases."
[[ ${#endpoints[@]} == 1 && ${endpoints[0]} == "$context" && ${#statuses[@]} == 1 && ${statuses[0]} == running ]] || \
    fail 'Cannot verify that the running builder uses the active context. Check docker buildx inspect.'

if ! result=$(docker image inspect --format '{{.Id}}' -- "$image" 2>&1); then
    case "$result" in
        *'No such image:'*|*'No such object:'*)
            fail 'Required local base image is missing. Build it with IMAGE_OUTPUT=local or load the matching archive (docker load) in this context.' ;;
        *) fail "Cannot inspect local image: $result" ;;
    esac
fi
[[ $result == sha256:* ]] || fail 'Image inspection returned no recognizable image ID.'
printf 'Profile: %s  Base: %s (%s)  Context: %s  Builder: %s (%s)\n' \
    "$profile" "$image" "$result" "$context" "$builder" "$driver"
