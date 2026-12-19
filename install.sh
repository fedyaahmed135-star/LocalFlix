#!/bin/sh
set -eu

APP_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
RUNNER="$APP_DIR/run.sh"
APP_ID=localflix
APP_NAME=LocalFlix

if ! command -v cargo >/dev/null 2>&1; then
    printf 'Rust və Cargo tələb olunur. Rust quraşdırın və install.sh faylını yenidən başladın.\n' >&2
    exit 1
fi

cargo build --release --manifest-path "$APP_DIR/rust/indexer/Cargo.toml"

chmod +x "$RUNNER"
mkdir -p "$HOME/.local/share/applications"

write_launcher() {
    TARGET=$1
    mkdir -p "$(dirname -- "$TARGET")"
    cat > "$TARGET" <<EOF
[Desktop Entry]
Name=$APP_NAME
Comment=Offline video library
Exec=/bin/sh "$RUNNER"
Icon=video-x-generic
Terminal=false
Type=Application
Categories=AudioVideo;Video;Player;
StartupNotify=true
EOF
    chmod +x "$TARGET"
    if command -v gio >/dev/null 2>&1; then
        gio set "$TARGET" metadata::trusted true 2>/dev/null || true
    fi
}

write_launcher "$HOME/.local/share/applications/$APP_ID.desktop"

if command -v xdg-user-dir >/dev/null 2>&1; then
    DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || true)
else
    DESKTOP_DIR=
fi
if [ -z "$DESKTOP_DIR" ] || [ "$DESKTOP_DIR" = "$HOME" ]; then
    DESKTOP_DIR="$HOME/Desktop"
fi
write_launcher "$DESKTOP_DIR/$APP_NAME.desktop"

printf 'LocalFlix qısayolu yaradıldı: %s\n' "$DESKTOP_DIR/$APP_NAME.desktop"
printf 'Tətbiq qovluğu: %s\n' "$APP_DIR"
if ! python3 -c "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk" >/dev/null 2>&1; then
    printf 'Qeyd: bu kompüterdə Python GTK 3 (PyGObject) quraşdırılmalıdır.\n'
fi
if ! command -v yt-dlp >/dev/null 2>&1; then
    printf 'Qeyd: YouTube endirməsi üçün yt-dlp quraşdırılmalıdır.\n'
fi
if ! command -v ffmpeg >/dev/null 2>&1; then
    printf 'Qeyd: video örtük şəkilləri üçün ffmpeg quraşdırılmalıdır.\n'
fi
