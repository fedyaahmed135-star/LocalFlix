"""Search indexed video paths by their visible file name."""
from pathlib import Path


def search_videos(paths, query):
    query = query.strip().casefold()
    if not query:
        return list(paths)
    return [path for path in paths if query in Path(path).stem.casefold()]
