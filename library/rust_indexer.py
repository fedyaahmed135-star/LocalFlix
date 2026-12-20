"""Run the Rust video indexer for mounted local storage."""
import os
import subprocess
from pathlib import Path


class IndexerError(RuntimeError):
    pass


def _project_root():
    return Path(__file__).resolve().parent.parent


def _binary_path():
    return _project_root() / 'rust' / 'indexer' / 'target' / 'release' / 'localflix-indexer'


def _cache_path():
    return Path.home() / '.cache' / 'localflix' / 'video-index-v3-user-mp4.db'


def _ensure_indexer():
    binary = _binary_path()
    source_files = [
        _project_root() / 'rust' / 'indexer' / 'Cargo.toml',
        _project_root() / 'rust' / 'indexer' / 'src' / 'main.rs',
    ]
    if binary.is_file() and all(binary.stat().st_mtime >= source.stat().st_mtime for source in source_files):
        return binary
    manifest = source_files[0]
    try:
        result = subprocess.run(
            ['cargo', 'build', '--release', '--manifest-path', str(manifest)],
            cwd=_project_root(), capture_output=True, text=True, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise IndexerError(f'Rust video indexer could not be built: {exc}') from exc
    if result.returncode != 0 or not binary.is_file():
        detail = result.stderr.strip() or result.stdout.strip() or 'cargo build failed'
        raise IndexerError(f'Rust video indexer could not be built: {detail}')
    return binary


def scan_entire_device(roots=None):
    """Return videos from accessible mounted filesystems, using Rust for traversal."""
    binary = _ensure_indexer()
    cache = _cache_path()
    command = [str(binary), '--cache', str(cache)]
    if roots:
        for root in roots:
            command.extend(['--root', os.fspath(root)])
    try:
        result = subprocess.run(command, capture_output=True, timeout=None)
    except OSError as exc:
        raise IndexerError(f'Rust video indexer could not run: {exc}') from exc
    if result.returncode != 0:
        detail = result.stderr.decode('utf-8', errors='replace').strip()
        raise IndexerError(detail or 'Rust video indexer failed')
    return [os.fsdecode(path) for path in result.stdout.split(b'\0') if path]


def load_cached_videos():
    """Load the last index quickly while a fresh device scan runs in the background."""
    binary = _binary_path()
    cache = _cache_path()
    if not binary.is_file() or not cache.is_file():
        return []
    try:
        result = subprocess.run(
            [str(binary), '--cache', str(cache), '--cached-only'],
            capture_output=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if result.returncode != 0:
        return []
    return [os.fsdecode(path) for path in result.stdout.split(b'\0') if path]
