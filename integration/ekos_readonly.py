"""Read-only Ekos telemetry. No HTTP server, command routes or hardware writes.

Fixed D-Bus queries only. Publishes an atomic, allowlisted snapshot for the
existing static /pwa/ route. This never starts KStars, Ekos or INDI.
"""
from pathlib import Path
import argparse, json, os, re, shutil, subprocess, time

SERVICE = 'org.kde.kstars'
GET = 'org.freedesktop.DBus.Properties.Get'
QUERIES = {
    'owner': ['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.NameHasOwner', SERVICE],
    'identity': ['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.GetNameOwner', SERVICE],
    'ekos': [SERVICE, '/KStars/Ekos', GET, 'org.kde.kstars.Ekos', 'ekosStatus'],
    'indi': [SERVICE, '/KStars/Ekos', GET, 'org.kde.kstars.Ekos', 'indiStatus'],
    'devices': [SERVICE, '/KStars/INDI', 'org.kde.kstars.INDI.getDevices'],
}
for module in ['Capture', 'Mount', 'Focus', 'Align', 'Guide']:
    QUERIES[module] = [SERVICE, '/KStars/Ekos/'+module, GET,
                       'org.kde.kstars.Ekos.'+module, 'status']


class Reader:
    def __init__(self):
        self.executable = shutil.which('qdbus6')
        self.owner = None

    def bind(self, owner):
        if owner is not None and not re.fullmatch(r':\d+\.\d+', owner):
            raise ValueError('Invalid unique bus owner')
        self.owner = owner

    def query(self, key):
        args = list(QUERIES[key])  # No arbitrary method or arguments.
        if key not in ['owner', 'identity']:
            if not self.owner:
                return None
            args[0] = self.owner  # Cannot auto-start KStars if it exits mid-poll.
        if not self.executable:
            return None
        try:
            result = subprocess.run([self.executable, '--session', *args],
                                    capture_output=True, text=True, timeout=2,
                                    check=False, env=os.environ.copy())
            if result.returncode or len(result.stdout) > 16384:
                return None
            return result.stdout.strip()
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            return None


def number(value, maximum=64):
    if isinstance(value, str) and re.fullmatch(r'\d{1,3}', value):
        n = int(value)
        if 0 <= n <= maximum:
            return n
    return None


def collect(reader, clock=time.time):
    started = clock()
    reader.bind(None)
    owner = reader.query('owner')
    available = True if owner == 'true' else False if owner == 'false' else None
    if available is True:
        identity = reader.query('identity')
        if identity is not None and re.fullmatch(r':\d+\.\d+', identity):
            reader.bind(identity)
        else:
            available = None
    data = dict(schemaVersion=1, source='ekos-dbus', readOnly=True,
                commandsEnabled=False, kstars=dict(available=available),
                ekos=dict(status=None, indiStatus=None),
                devices=dict(known=False, names=[]),
                modules={m: None for m in ['Capture', 'Mount', 'Focus', 'Align', 'Guide']})
    # NameHasOwner checks the bus without activating a missing KStars service.
    if available is True:
        data['ekos']['status'] = number(reader.query('ekos'), 3)
        data['ekos']['indiStatus'] = number(reader.query('indi'), 3)
        raw = reader.query('devices')
        if raw is not None:
            names = [n for n in raw.splitlines() if n]
            if len(names) <= 64 and all(len(n) <= 96 and not any(ord(c) < 32 for c in n) for n in names):
                data['devices'] = dict(known=True, names=names)
        for module in data['modules']:
            data['modules'][module] = number(reader.query(module))
    data['observedAt'] = round(started * 1000)
    data['collectedMs'] = max(0, round((clock() - started) * 1000))
    return data


def publish(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.partial')
    temp.write_text(json.dumps(data, ensure_ascii=True), encoding='utf-8')
    os.replace(temp, path)


def main():
    import fcntl  # Pi only; importing the model for tests works elsewhere.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    run = root/'run'; run.mkdir(exist_ok=True)
    with (run/'ekos-readonly.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Collector already running')
        (run/'ekos-readonly.pid').write_text(str(os.getpid()))
        reader = Reader()
        while True:
            publish(root/'frontend/telemetry/ekos.json', collect(reader))
            if not args.watch:
                break
            time.sleep(5)


if __name__ == '__main__':
    main()
