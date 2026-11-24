"""Read-only Ekos telemetry. No HTTP server, command routes or hardware writes.

Fixed D-Bus queries only. Publishes an atomic, allowlisted snapshot for the
existing static /pwa/ route. This never starts KStars, Ekos or INDI.
"""
from pathlib import Path
import argparse, json, math, os, re, shutil, subprocess, time

SERVICE = 'org.kde.kstars'
GET = 'org.freedesktop.DBus.Properties.Get'
QUERIES = {
    'owner': ['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.NameHasOwner', SERVICE],
    'identity': ['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.GetNameOwner', SERVICE],
    'ekos': [SERVICE, '/KStars/Ekos', GET, 'org.kde.kstars.Ekos', 'ekosStatus'],
    'indi': [SERVICE, '/KStars/Ekos', GET, 'org.kde.kstars.Ekos', 'indiStatus'],
    'devices': [SERVICE, '/KStars/INDI', 'org.kde.kstars.INDI.getDevices'],
    'profiles': [SERVICE, '/KStars/Ekos', 'org.kde.kstars.Ekos.getProfiles'],
    'version': [SERVICE, '/KStars', GET, 'org.kde.kstars', 'version'],
    'scheduler': [SERVICE, '/KStars/Ekos/Scheduler', GET, 'org.kde.kstars.Ekos.Scheduler', 'status'],
    'schedulerProfile': [SERVICE, '/KStars/Ekos/Scheduler', GET, 'org.kde.kstars.Ekos.Scheduler', 'profile'],
}
for module in ['Capture', 'Mount', 'Focus', 'Align', 'Guide']:
    QUERIES[module] = [SERVICE, '/KStars/Ekos/'+module, GET,
                       'org.kde.kstars.Ekos.'+module, 'status']

# Only cached INDI values: never setNumber/setSwitch/sendProperty or BLOBs.
# tuple: property, element, kind, minimum, maximum, requires connected driver.
FIELDS = {
    'connected': ('CONNECTION', 'CONNECT', 'switch', None, None, False),
    'raHoursEOD': ('EQUATORIAL_EOD_COORD', 'RA', 'number', 0, 24, True),
    'decDegreesEOD': ('EQUATORIAL_EOD_COORD', 'DEC', 'number', -90, 90, True),
    'tracking': ('TELESCOPE_TRACK_STATE', 'TRACK_ON', 'switch', None, None, True),
    'parked': ('TELESCOPE_PARK', 'PARK', 'switch', None, None, True),
    'sensorWidthPx': ('CCD_INFO', 'CCD_MAX_X', 'number', 1, 200000, False),
    'sensorHeightPx': ('CCD_INFO', 'CCD_MAX_Y', 'number', 1, 200000, False),
    'pixelWidthUm': ('CCD_INFO', 'CCD_PIXEL_SIZE_X', 'number', .01, 1000, False),
    'pixelHeightUm': ('CCD_INFO', 'CCD_PIXEL_SIZE_Y', 'number', .01, 1000, False),
    'bitDepth': ('CCD_INFO', 'CCD_BITSPERPIXEL', 'number', 1, 64, False),
    'exposureSeconds': ('CCD_EXPOSURE', 'CCD_EXPOSURE_VALUE', 'number', 0, 86400, True),
    'focusPosition': ('ABS_FOCUS_POSITION', 'FOCUS_ABSOLUTE_POSITION', 'number', 0, 1e12, True),
    'rotatorAngle': ('ABS_ROTATOR_ANGLE', 'ANGLE', 'number', -360, 360, True),
}


def safe_names(raw):
    if raw is None:
        return None
    names = list(dict.fromkeys(n for n in raw.splitlines() if n))
    return names if len(names) <= 64 and all(len(n) <= 96 and not any(ord(c) < 32 for c in n) for n in names) else None


class Reader:
    def __init__(self):
        self.executable = shutil.which('qdbus6')
        self.owner = None
        self.deadline = None

    def begin(self):
        self.deadline = time.monotonic() + 8

    def _run(self, args, limit=16384):
        remaining = 2 if self.deadline is None else min(2, self.deadline-time.monotonic())
        if not self.executable or remaining < .05:
            return None
        try:
            result = subprocess.run([self.executable, '--session', *args],
                                    capture_output=True, text=True, timeout=remaining,
                                    check=False, env=os.environ.copy())
            return result.stdout.strip() if result.returncode == 0 and len(result.stdout) <= limit else None
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            return None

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
        return self._run(args)

    def device_properties(self, device):
        if not self.owner or safe_names(device) != [device]:
            return None
        raw = self._run([self.owner, '/KStars/INDI', 'org.kde.kstars.INDI.getProperties', device], 131072)
        if raw is None:
            return None
        # Do not publish the list: it can contain sensitive/non-allowlisted keys.
        prefix = device+'.'
        return {line[len(prefix):] for line in raw.splitlines() if line.startswith(prefix)}

    def device_value(self, device, field):
        prop, element, kind, _, _, _ = FIELDS[field]  # Reject arbitrary keys.
        if not self.owner or safe_names(device) != [device]:
            return None
        getter = 'getSwitch' if kind == 'switch' else 'getNumber'
        return self._run([self.owner, '/KStars/INDI', 'org.kde.kstars.INDI.'+getter, device, prop, element])


def equipment(reader, names):
    result = []
    for name in names[:8]:
        props = reader.device_properties(name)
        values = {field: None for field in FIELDS}
        for field, (prop, element, kind, lo, hi, connected) in FIELDS.items():
            if props is None or prop+'.'+element not in props or connected and values['connected'] is not True:
                continue
            raw = reader.device_value(name, field)
            if kind == 'switch':
                values[field] = True if raw == 'On' else False if raw == 'Off' else None
            else:
                try:
                    v = float(raw)
                    if math.isfinite(v) and lo <= v <= hi:
                        values[field] = v
                except (TypeError, ValueError):
                    pass
        fields = [field for field, (prop, element, *_) in FIELDS.items() if props is not None and prop+'.'+element in props]
        result.append(dict(name=name, propertiesKnown=props is not None, fields=fields, values=values))
    return result


def number(value, maximum=64):
    if isinstance(value, str) and re.fullmatch(r'\d{1,3}', value):
        n = int(value)
        if 0 <= n <= maximum:
            return n
    return None


def collect(reader, clock=time.time):
    started = clock()
    if hasattr(reader, 'begin'):
        reader.begin()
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
    data['configuration'] = dict(version=None, profileNames=None, schedulerStatus=None, schedulerProfile=None)
    data['equipment'] = []
    # NameHasOwner checks the bus without activating a missing KStars service.
    if available is True:
        data['ekos']['status'] = number(reader.query('ekos'), 3)
        data['ekos']['indiStatus'] = number(reader.query('indi'), 3)
        raw = reader.query('devices')
        if raw is not None:
            names = safe_names(raw)
            if names is not None:
                data['devices'] = dict(known=True, names=names)
        for module in data['modules']:
            data['modules'][module] = number(reader.query(module))
        version = reader.query('version')
        data['configuration']['version'] = version if isinstance(version, str) and re.fullmatch(r'[0-9][0-9A-Za-z.+~-]{0,39}', version) else None
        data['configuration']['profileNames'] = safe_names(reader.query('profiles'))
        data['configuration']['schedulerStatus'] = number(reader.query('scheduler'))
        profile = reader.query('schedulerProfile')
        data['configuration']['schedulerProfile'] = profile if profile and safe_names(profile) == [profile] else None
        if data['devices']['known'] and hasattr(reader, 'device_properties'):
            data['equipment'] = equipment(reader, data['devices']['names'])
    data['equipmentTruncated'] = len(data['devices']['names']) > len(data['equipment'])
    data['collectionComplete'] = getattr(reader, 'deadline', None) is None or time.monotonic() < reader.deadline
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
