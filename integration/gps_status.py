"""Satellite-only gpsd monitor. No coordinates, serial access or device commands.

Opening the fixed loopback subscription requires an operator-created runtime
authorization file. Installing this code alone never contacts gpsd.
"""
import json
import socket
import threading
import time
from pathlib import Path

AUTHORIZATION = Path(__file__).resolve().parents[1] / 'run/gps-monitor.enabled'
FRESH_SECONDS = 15


def count(value):
    return value if type(value) is int and 0 <= value <= 512 else None


def satellite_counts(report):
    satellites = report.get('satellites')
    if not isinstance(satellites, list):
        visible, used = count(report.get('nSat')), count(report.get('uSat'))
        return (used, visible) if used is None or visible is None or used <= visible else (None, None)
    if len(satellites) > 512:
        return None, None
    # Multiple signal bands from one satellite must not inflate the count.
    unique = {}
    for sat in satellites:
        if not isinstance(sat, dict):
            return None, None
        gnss, sv, prn = sat.get('gnssid'), sat.get('svid'), sat.get('PRN')
        if type(gnss) is int and 0 <= gnss <= 255 and type(sv) is int and 1 <= sv <= 1024:
            key = ('gnss', gnss, sv)
        elif type(prn) is int and 1 <= prn <= 4096:
            key = ('prn', prn)
        else:
            return None, None
        if type(sat.get('used')) is not bool:
            return None, None
        unique[key] = unique.get(key, False) or sat['used']
    return sum(unique.values()), len(unique)


class GPSMonitor:
    def __init__(self, authorized=None, clock=time.monotonic, connector=socket.create_connection):
        self.authorized = authorized or (lambda: AUTHORIZATION.is_file() and not AUTHORIZATION.is_symlink())
        self.clock, self.connector = clock, connector
        self.lock = threading.RLock()
        self.thread = None
        self.connected = False
        self.records = {}

    def ingest(self, report):
        if not isinstance(report, dict) or report.get('class') not in ['SKY', 'TPV']:
            return
        device = report.get('device')
        if not isinstance(device, str) or not 0 < len(device) <= 256:
            return
        with self.lock:
            if device not in self.records and len(self.records) >= 8:
                return
            rec = self.records.setdefault(device, {})
            if report['class'] == 'SKY':
                rec['used'], rec['visible'] = satellite_counts(report)
                rec['skyAt'] = self.clock()
            else:
                mode = report.get('mode')
                # Ignore simulated fixes. Never retain lat/lon/time or raw reports.
                rec['mode'] = mode if type(mode) is int and mode in [0, 1, 2, 3] and report.get('status') != 8 else None
                rec['fixAt'] = self.clock()

    def snapshot(self):
        result = dict(schemaVersion=1, source='gpsd', simulated=False,
                      state='awaiting-authorization', used=None, visible=None, fix=None)
        with self.lock:
            if not self.authorized():
                self.records.clear()
                return result
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._monitor, daemon=True, name='gps-satellites')
                self.thread.start()
            if not self.connected:
                return dict(result, state='unavailable')
            now = self.clock()
            active = [r for r in self.records.values() if now - max(r.get('skyAt', -1e9), r.get('fixAt', -1e9)) <= FRESH_SECONDS]
            if len(active) > 1:
                return dict(result, state='multiple-receivers')
            if not active:
                return dict(result, state='no-data')
            rec = active[0]
            if now - rec.get('skyAt', -1e9) > FRESH_SECONDS:
                return dict(result, state='no-data')
            used, visible = rec.get('used'), rec.get('visible')
            if used is None and visible is None:
                return dict(result, state='no-data')
            mode = rec.get('mode') if now - rec.get('fixAt', -1e9) <= FRESH_SECONDS else None
            return dict(result, state='fix' if mode in [2, 3] else 'searching',
                        used=used, visible=visible, fix=mode if mode in [2, 3] else None)

    def _monitor(self):
        while self.authorized():
            try:
                with self.connector(('127.0.0.1', 2947), timeout=2) as sock:
                    sock.settimeout(2)
                    # WATCH changes only this client subscription, never DEVICE settings.
                    sock.sendall(b'?WATCH={"enable":true,"json":true};\n')
                    with self.lock:
                        self.connected = True
                        self.records.clear()
                    pending = b''
                    while self.authorized():
                        try:
                            chunk = sock.recv(8192)
                        except socket.timeout:
                            continue
                        if not chunk:
                            break
                        pending += chunk
                        if len(pending) > 65536:
                            break
                        while b'\n' in pending:
                            line, pending = pending.split(b'\n', 1)
                            if len(line) > 16384:
                                continue
                            try:
                                self.ingest(json.loads(line))
                            except (ValueError, UnicodeError):
                                pass
            except (OSError, ValueError):
                pass
            finally:
                with self.lock:
                    self.connected = False
                    self.records.clear()
            # No busy reconnect loop, no automatic device/service configuration.
            for _ in range(5):
                if not self.authorized():
                    return
                time.sleep(1)


GPS = GPSMonitor()
