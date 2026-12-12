"""Find local video files and provide simple title search."""
import os
import re
import configparser
from pathlib import Path

VIDEO_EXTS = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.m4v', '.mpeg', '.mpg', '.wmv', '.flv', '.ogv', '.3gp'}
YT_DLP_FRAGMENT = re.compile(r'\.f\d+(?:-\d+)?\.[^.]+$', re.IGNORECASE)


def detect_obs_recording_folders(config_root=None):
    """Read configured OBS recording destinations without changing OBS settings."""
    root = Path(config_root) if config_root else Path.home() / '.config' / 'obs-studio' / 'basic' / 'profiles'
    folders = set()
    if not root.is_dir():
        return []
    for profile in root.glob('*/basic.ini'):
        config = configparser.ConfigParser()
        try:
            config.read(profile, encoding='utf-8')
        except (OSError, configparser.Error):
            continue
        for section, keys in [('AdvOut', ('RecFilePath', 'FFFilePath')), ('SimpleOutput', ('FilePath',))]:
            if not config.has_section(section):
                continue
            for key in keys:
                folder = config.get(section, key, fallback='').strip()
                if folder and os.path.isdir(os.path.expanduser(folder)):
                    folders.add(os.path.abspath(os.path.expanduser(folder)))
    return sorted(folders)


def scan_videos(folders, flat_folders=()):
    found = set()
    for folder in folders:
        if not os.path.isdir(folder):
            continue
        for base, _dirs, files in os.walk(folder):
            for name in files:
                path = os.path.join(base, name)
                if (Path(name).suffix.lower() in VIDEO_EXTS
                        and not name.endswith(('.part', '.ytdl'))
                        and not YT_DLP_FRAGMENT.search(name)):
                    found.add(path)
    for folder in flat_folders:
        if not os.path.isdir(folder):
            continue
        try:
            for entry in os.scandir(folder):
                if (entry.is_file() and Path(entry.name).suffix.lower() in VIDEO_EXTS
                        and not entry.name.endswith(('.part', '.ytdl'))
                        and not YT_DLP_FRAGMENT.search(entry.name)):
                    found.add(entry.path)
        except OSError:
            continue
    return sorted(found, key=lambda path: os.path.basename(path).casefold())


def search_videos(paths, query):
    query = query.strip().casefold()
    if not query:
        return list(paths)
    return [path for path in paths if query in Path(path).stem.casefold()]
