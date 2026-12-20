#!/bin/sh
set -eu

APP_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
IMAGE=${LOCALFLIX_IMAGE:-ghcr.io/fedyaahmed135-star/localflix:latest}
HOST_HOME=${HOME:?HOME must be set}
HOST_UID=$(id -u)
HOST_GID=$(id -g)

if ! command -v docker >/dev/null 2>&1; then
    printf 'Docker Engine is required. Install and start Docker, then run this script again.\n' >&2
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    printf 'Docker is not available. Start Docker Engine and check your account permissions.\n' >&2
    exit 1
fi

if ! docker pull "$IMAGE" >/dev/null 2>&1; then
    if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
        printf 'Published image unavailable. Building LocalFlix from the downloaded source...\n'
        docker build --tag "$IMAGE" "$APP_DIR"
    fi
fi

set -- run --rm --init \
    --user "$HOST_UID:$HOST_GID" \
    --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --mount "type=bind,source=/,target=/host-root,readonly,bind-propagation=rslave" \
    --mount "type=bind,source=$HOST_HOME,target=/host-root$HOST_HOME" \
    --env "HOME=/host-root$HOST_HOME" \
    --env "DISPLAY=${DISPLAY:-}" \
    --env XDG_RUNTIME_DIR=/tmp/localflix-runtime

if [ -n "${XDG_RUNTIME_DIR:-}" ] && [ -d "$XDG_RUNTIME_DIR" ]; then
    set -- "$@" --mount "type=bind,source=$XDG_RUNTIME_DIR,target=/tmp/localflix-runtime"
    if [ -n "${WAYLAND_DISPLAY:-}" ]; then
        set -- "$@" --env "WAYLAND_DISPLAY=$WAYLAND_DISPLAY" --env GDK_BACKEND=wayland,x11
    fi
    if [ -S "$XDG_RUNTIME_DIR/pulse/native" ]; then
        set -- "$@" --env PULSE_SERVER=unix:/tmp/localflix-runtime/pulse/native
    fi
fi

if [ -d /tmp/.X11-unix ]; then
    set -- "$@" --mount type=bind,source=/tmp/.X11-unix,target=/tmp/.X11-unix
fi

XAUTHORITY_FILE=${XAUTHORITY:-$HOST_HOME/.Xauthority}
if [ -f "$XAUTHORITY_FILE" ]; then
    set -- "$@" --mount "type=bind,source=$XAUTHORITY_FILE,target=/tmp/localflix.Xauthority,readonly" \
        --env XAUTHORITY=/tmp/localflix.Xauthority
fi

set -- "$@" "$IMAGE"
exec docker "$@"
