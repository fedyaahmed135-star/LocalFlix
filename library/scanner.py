"""Find local video files and provide simple title search."""
import os
import re
from pathlib import Path

VIDEO_EXTS = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.m4v', '.mpeg', '.mpg', '.wmv', '.flv', '.ogv', '.3gp'}
YT_DLP_FRAGMENT = re.compile(r'\.f\d+(?:-\d+)?\.[^.]+$', re.IGNORECASE)


def scan_videos(folders):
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
    return sorted(found, key=lambda path: os.path.basename(path).casefold())


def search_videos(paths, query):
    query = query.strip().casefold()
    if not query:
        return list(paths)
    return [path for path in paths if query in Path(path).stem.casefold()]
