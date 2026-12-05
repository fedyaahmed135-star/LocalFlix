"""Open a local video in the system video player."""
import shutil
import subprocess


class PlayerError(RuntimeError):
    pass


def play_video(path):
    player = shutil.which('mpv')
    command = [player, '--', path] if player else ['xdg-open', path]
    try:
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        raise PlayerError(str(exc)) from exc
