#!/usr/bin/env bash
# Sourced by both release scripts. Keep ref, tag and build target selection there.
set -euo pipefail

build_image() {
    local dockerfile=$1 cache_dir=$2 image_tag=$3 archive_stem=$4 description=$5
    shift 5  # remaining arguments are family-specific Buildx options
    local mode=${IMAGE_OUTPUT:-archive} output_dir=${OUTPUT_DIR:-dist/images}
    local level=${ZSTD_LEVEL:-3} window=${ZSTD_LONG:-27}
    local exporter
    case "$mode" in
        archive|local) exporter=type=docker ;;
        registry) exporter=type=image,push=true,oci-mediatypes=true ;;
        *)
            echo "Unsupported IMAGE_OUTPUT: $mode. Expected archive, local, or registry" >&2
            return 2 ;;
    esac

    local -a cache_args=(--cache-to "type=local,dest=${cache_dir},mode=max")
    if [[ -f "${cache_dir}/index.json" ]]; then
        cache_args=(--cache-from "type=local,src=${cache_dir}" "${cache_args[@]}")
    fi

    mkdir -p "$output_dir"
    echo "Building ${image_tag} from ${description}"
    docker buildx build -f "$dockerfile" "$@" "${cache_args[@]}" -t "$image_tag" \
        --output "${exporter},compression=zstd,compression-level=${level},force-compression=true" .

    case "$mode" in
        registry) echo "Pushed ${image_tag} with zstd-compressed OCI layers" ;;
        local) echo "Loaded ${image_tag} into the local Docker image store" ;;
        archive)
            local archive="${output_dir}/${archive_stem}.docker.tar.zst"
            local -a zstd_args=(-T0 "-${level}" "--long=${window}" -f)
            if [[ "$level" =~ ^[0-9]+$ ]] && (( level > 19 )); then
                zstd_args=(--ultra "${zstd_args[@]}")
            fi
            echo "Exporting ${archive}"
            docker image save "$image_tag" | zstd "${zstd_args[@]}" -o "$archive"
            echo "Wrote ${archive}" ;;
    esac
}
