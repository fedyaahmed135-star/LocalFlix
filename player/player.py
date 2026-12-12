"""Open a local video in the system video player."""
import shutil
import subprocess


class PlayerError(RuntimeError):
    pass


def play_video(path):
    player = shutil.which('mpv')
    if player:
        osc_options = ','.join((
            'osc-layout=slimbottombar',
            'osc-icon_style=classic',
            'osc-seekbarstyle=bar',
            'osc-seekrangestyle=none',
            'osc-scalewindowed=1.2',
            'osc-scalefullscreen=1.1',
            'osc-hidetimeout=1500',
            'osc-background_color=#111318',
            'osc-timecode_color=#FFFFFF',
            'osc-title_color=#FFFFFF',
            'osc-buttons_color=#FFFFFF',
        ))
        command = [player, f'--script-opts={osc_options}', '--', path]
    else:
        command = ['xdg-open', path]
    try:
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        raise PlayerError(str(exc)) from exc
