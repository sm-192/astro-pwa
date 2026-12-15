"""Read-only gpsd monitor. No serial access or device commands.

Opening the fixed loopback subscription requires an operator-created runtime
authorization file. Installing this code alone never contacts gpsd.
"""
import json
import datetime
import math
import socket
import threading
import time
from pathlib import Path

AUTHORIZATION = Path(__file__).resolve().parents[1] / 'run/gps-monitor.enabled'
FRESH_SECONDS = 15


def count(value):
    return value if type(value) is int and 0 <= value <= 512 else None


def numeric(value, low, high):
    return type(value) in [int, float] and math.isfinite(value) and low <= value <= high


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
        if not isinstance(report, dict) or report.get('class') not in ['SKY', 'TPV', 'PPS']:
            return
        device = report.get('device')
        if not isinstance(device, str) or not 0 < len(device) <= 256:
            return
        with self.lock:
            if device not in self.records and len(self.records) >= 8:
                return
            rec = self.records.setdefault(device, {})
            if report['class']=='PPS':
                seconds,nanos=report.get('real_sec'),report.get('real_nsec')
                if type(seconds) is int and 1577836800<=seconds<=4133980800 and type(nanos) is int and 0<=nanos<1000000000 and numeric(report.get('precision'),-40,0):
                    rec['ppsUTC']=(seconds+nanos/1e9,self.clock())
                else:rec.pop('ppsUTC',None)
                return
            if report['class'] == 'SKY':
                # gpsd interleaves DOP-only reports with complete satellite lists.
                # An omitted field is not a new zero or a refreshed measurement.
                if not any(k in report for k in ['satellites', 'nSat', 'uSat']):
                    return
                rec['used'], rec['visible'] = satellite_counts(report)
                rec['skyAt'] = self.clock()
            else:
                mode = report.get('mode')
                # Ignore simulated fixes. Retain only validated fields in RAM.
                rec['mode'] = mode if type(mode) is int and mode in [0, 1, 2, 3] and report.get('status') != 8 else None
                rec['fixAt'] = self.clock()
                if rec['mode'] not in [2, 3]:
                    for key in ['position', 'positionAt', 'height', 'heightAt', 'ellipsoidHeight', 'ellipsoidAt', 'gpsUTC', 'timeSequence', 'timeCount']:
                        rec.pop(key, None)
                    return
                lat, lon = report.get('lat'), report.get('lon')
                if mode == 3 and numeric(report.get('altHAE'), -500, 20000):
                    rec['ellipsoidHeight'], rec['ellipsoidAt'] = report['altHAE'], self.clock()
                if numeric(lat, -90, 90) and numeric(lon, -180, 180):
                    height = report.get('altMSL') if mode == 3 else None
                    if numeric(height, -500, 20000):
                        rec['height'], rec['heightAt'] = height, self.clock()
                    elif mode == 3 and self.clock()-rec.get('heightAt', -1e9) <= FRESH_SECONDS:
                        height = rec.get('height')
                    rec['position'] = dict(latitude=lat, longitude=lon,
                                           elevation=height if numeric(height, -500, 20000) else None)
                    rec['positionAt'] = self.clock()
                elif 'lat' in report or 'lon' in report:
                    rec.pop('position', None);rec.pop('positionAt', None)
                if mode != 3:
                    rec.pop('gpsUTC', None);rec.pop('timeSequence', None);rec['timeCount'] = 0
                    rec.pop('height', None);rec.pop('heightAt', None)
                    rec.pop('ellipsoidHeight', None);rec.pop('ellipsoidAt', None)
                    if rec.get('position'):rec['position']['elevation'] = None
                else:
                    try:
                        instant = datetime.datetime.fromisoformat(report.get('time', '').replace('Z', '+00:00'))
                        assert instant.tzinfo is not None and 2020 <= instant.year <= 2100
                        utc = instant.timestamp()
                        previous = rec.get('timeSequence')
                        if previous is None or utc != previous[0]:
                            continuous = previous and 0 < utc-previous[0] <= 5 and abs((utc-previous[0])-(self.clock()-previous[1])) < 1.5
                            if previous and not continuous:rec.pop('gpsUTC', None)
                            rec['timeCount'] = rec.get('timeCount', 0)+1 if continuous else 1
                            rec['timeSequence'] = (utc, self.clock())
                        # NMEA UTC may omit leap metadata. Accept only if independently
                        # corroborated by fresh GPSD PPS UTC from this SAME receiver.
                        leap_known=type(report.get('leapseconds')) is int and 0<report['leapseconds']<64
                        pps=rec.get('ppsUTC')
                        pps_agrees=bool(pps and 0<=self.clock()-pps[1]<=2 and abs(pps[0]+self.clock()-pps[1]-utc)<=1.5)
                        if rec.get('timeCount', 0) >= 3 and (leap_known or pps_agrees) and (not rec.get('gpsUTC') or rec['gpsUTC'][0] != utc):
                            rec['gpsUTC'] = (utc, self.clock())
                            rec['timeValidation']='leap-metadata' if leap_known else 'gpsd-pps-agreement'
                    except (ValueError, TypeError, AttributeError, AssertionError, OverflowError):
                        if 'time' in report:
                            rec.pop('gpsUTC', None);rec.pop('timeSequence', None);rec['timeCount'] = 0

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

    def observer_snapshot(self):
        """Precise location only for the local observer endpoint, never logs/disk."""
        result = dict(self.snapshot(), observer=None)
        with self.lock:
            if not self.authorized() or not self.connected:
                return result
            now = self.clock()
            active = [r for r in self.records.values() if now-max(r.get('skyAt', -1e9), r.get('fixAt', -1e9)) <= FRESH_SECONDS]
            if len(active) != 1:return result
            rec = active[0]
            if rec.get('mode') not in [2, 3] or now-rec.get('fixAt', -1e9)>FRESH_SECONDS or now-rec.get('positionAt', -1e9)>FRESH_SECONDS:
                return result
            utc = rec.get('gpsUTC')
            trusted = bool(utc and now-utc[1] <= FRESH_SECONDS and rec['mode']==3)
            position = dict(rec['position'])
            if now-rec.get('heightAt', -1e9) > FRESH_SECONDS:position['elevation'] = None
            result['observer'] = dict(position, source='gpsd', fix=rec['mode'],
                heightEllipsoid=rec.get('ellipsoidHeight') if rec['mode']==3 and now-rec.get('ellipsoidAt', -1e9)<=FRESH_SECONDS else None,
                utc=(utc[0]+now-utc[1] if trusted else time.time())*1000,
                timeSource='gpsd' if trusted else 'pi-clock',timeValidation=rec.get('timeValidation') if trusted else None,
                elevationReference='MSL' if position['elevation'] is not None else None)
            return result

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
