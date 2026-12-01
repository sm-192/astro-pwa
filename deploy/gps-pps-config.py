"""Generate optional Chrony PPS input, identifying GPIO18 rather than PPS index.

Runs before chronyd as root. Never opens UART, adjusts time or emits GPIO edges.
Missing/ambiguous PPS is a normal serial-only configuration, not a boot failure.
"""
from pathlib import Path
import os
import re
import subprocess

DIRECTIVE = 'refclock PPS {device} poll 3 dpoll 0 lock GPS maxlockage 2 refid PPS prefer precision 1e-7\n'


def find_gpio_pps(sysfs=Path('/sys'), devroot=Path('/dev')):
    names = set()
    for platform in (sysfs/'bus/platform/devices').glob('*pps*'):
        try:
            node = platform/'of_node'
            pins = (node/'gpios').read_bytes()
            if b'pps-gpio' not in (node/'compatible').read_bytes().split(b'\0'):
                continue
            if len(pins) != 12 or int.from_bytes(pins[4:8], 'big') != 18:
                continue
            if (platform/'driver').resolve().name != 'pps-gpio':
                continue
            names.update([platform.name, platform.name+'.-1'])
        except OSError:
            continue
    matches = []
    for source in (sysfs/'class/pps').glob('pps*'):
        try:
            if not re.fullmatch(r'pps[0-9]+', source.name) or (source/'name').read_text().strip() not in names:
                continue
            device = devroot/source.name
            if device.is_char_device():
                matches.append(device)
        except OSError:
            continue
    return matches[0] if len(matches) == 1 else None


def write_config(directory, device):
    directory.mkdir(mode=0o755, parents=True, exist_ok=True)
    text = '# Generated optional GPIO18 PPS; serial GPS remains available.\n'
    if device is not None:
        text += DIRECTIVE.format(device=device.as_posix())
    temporary = directory/'pps.conf.tmp'
    temporary.write_text(text, encoding='ascii')
    temporary.chmod(0o644)
    os.replace(temporary, directory/'pps.conf')


def main():
    # Bound the udev wait. PPS is optional and must not hold up boot indefinitely.
    try:
        subprocess.run(['/usr/bin/udevadm', 'settle', '--timeout=3'],
                       timeout=4, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    device = find_gpio_pps()
    write_config(Path('/run/chrony/astroberry-pps'), device)
    print('Astroberry: optional GPIO18 PPS configured' if device else
          'Astroberry: GPIO18 PPS unavailable; serial GPS only')


if __name__ == '__main__':
    main()
