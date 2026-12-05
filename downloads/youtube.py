"""YouTube link validation and yt-dlp integration."""
import shutil
import subprocess
from urllib.parse import urlparse


def is_youtube_url(url):
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or '').lower()
        return (parsed.scheme in ('http', 'https') and
                (host == 'youtu.be' or host == 'youtube.com' or host.endswith('.youtube.com')))
    except ValueError:
        return False


def ytdlp_available():
    return shutil.which('yt-dlp') is not None


def download_youtube(url, destination, on_progress=None):
    command = [
        'yt-dlp', '--no-playlist', '--continue', '--newline', '--progress',
        '--progress-template', 'download:%(progress._percent_str)s',
        '-f', 'bv*+ba/b', '--merge-output-format', 'mp4',
        '-o', str(destination / '%(title).180B [%(id)s].%(ext)s'), url,
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, bufsize=1)
    tail = []
    for line in process.stdout:
        line = line.strip()
        if not line:
            continue
        tail.append(line)
        tail = tail[-8:]
        if line.startswith('download:') and on_progress:
            on_progress(line.partition(':')[2])
    return process.wait(), '\n'.join(tail)
