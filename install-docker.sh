#!/bin/sh
set -eu

APP_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_NAME=LocalFlix

if ! command -v docker >/dev/null 2>&1; then
    printf 'Docker Engine is required to create the LocalFlix Docker shortcut.\n' >&2
    exit 1
fi

write_launcher() {
    TARGET=$1
    mkdir -p "$(dirname -- "$TARGET")"
    cat > "$TARGET" <<EOF_DESKTOP
[Desktop Entry]
Name=$APP_NAME
Comment=Offline video library
Exec="$APP_DIR/docker-run.sh"
Icon=video-x-generic
Terminal=true
Type=Application
Categories=AudioVideo;Video;Player;
StartupNotify=true
EOF_DESKTOP
    chmod +x "$TARGET"
}

mkdir -p "$HOME/.local/share/applications"
write_launcher "$HOME/.local/share/applications/localflix-docker.desktop"
if command -v xdg-user-dir >/dev/null 2>&1; then
    DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
else
    DESKTOP_DIR=
fi
if [ -z "$DESKTOP_DIR" ] || [ "$DESKTOP_DIR" = "$HOME" ]; then
    DESKTOP_DIR="$HOME/Desktop"
fi
write_launcher "$DESKTOP_DIR/$APP_NAME Docker.desktop"
printf 'LocalFlix Docker shortcut created: %s\n' "$DESKTOP_DIR/$APP_NAME Docker.desktop"
