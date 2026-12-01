"""Authorized GPS observer sync. No INDI, device, OS clock or session commands."""
import datetime as dt
import json
import math
import threading
import time


class NativeObserver:
    def __init__(self):
        import dbus
        self.dbus = dbus
        self.bus = dbus.SessionBus()
        # Resolve only an already running application; never auto-start it.
        self.owner = str(self.bus.get_name_owner('org.kde.kstars'))
        self.root = self.bus.get_object(self.owner, '/KStars', introspect=False)

    def idle(self):
        p = self.bus.get_object(self.owner, '/KStars/Ekos', introspect=False)
        return all(int(p.Get('org.kde.kstars.Ekos', k,
                   dbus_interface='org.freedesktop.DBus.Properties', timeout=2)) == 0
                   for k in ['ekosStatus', 'indiStatus'])

    def location(self):
        return json.loads(str(self.root.location(dbus_interface='org.kde.kstars', timeout=2)))

    def apply(self, observer):
        if not self.idle():
            raise RuntimeError('session-active')
        d = self.dbus
        if not self.root.setGPSLocation(d.Double(observer['longitude']),
                d.Double(observer['latitude']), d.Double(observer['elevation']),
                d.Double(0), dbus_interface='org.kde.kstars', timeout=3):
            raise RuntimeError('location-unconfirmed')
        site = self.location()
        if any(abs(float(site[k])-observer[k]) > tolerance for k, tolerance in
               [('latitude', 1e-5), ('longitude', 1e-5), ('elevation', 1)]):
            raise RuntimeError('location-unconfirmed')
        # Native GPS location chooses a timezone. setLocalTime expects THAT
        # local civil time, not UTC or the timezone of this Python process.
        offset = float(site['tz'])
        if not math.isfinite(offset) or not -14 <= offset <= 14:
            raise RuntimeError('timezone-invalid')
        local = dt.datetime.fromtimestamp(observer['utc']/1000, dt.timezone.utc) + dt.timedelta(hours=offset)
        if not self.idle():
            raise RuntimeError('session-active')
        self.root.setLocalTime(*[d.Int32(v) for v in
            (local.year, local.month, local.day, local.hour, local.minute, local.second)],
            dbus_interface='org.kde.kstars', timeout=3)
        clock = self.bus.get_object(self.owner, '/KStars/SimClock', introspect=False)
        clock.setClockScale(d.Double(1), dbus_interface='org.kde.kstars.SimClock', timeout=2)
        clock.start(dbus_interface='org.kde.kstars.SimClock', timeout=2)


class GPSSynchronizer:
    def __init__(self, gps, gate, safe, native=NativeObserver, clock=time.monotonic):
        self.gps, self.gate, self.safe, self.native, self.clock = gps, gate, safe, native, clock
        self.state = 'waiting-gps'
        self.last = None
        self.thread = None
        self.lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            return dict(state=self.state, source='gpsd', automatic=True)

    def tick(self):
        observer = self.gps.observer_snapshot().get('observer')
        state = 'waiting-gps'
        try:
            if not observer or observer.get('fix') != 3 or observer.get('timeSource') != 'gpsd':
                return
            if not all(type(observer.get(k)) in (int, float) and math.isfinite(observer[k])
                       for k in ['latitude', 'longitude', 'elevation', 'utc']):
                return
            if not (-90 <= observer['latitude'] <= 90 and -180 <= observer['longitude'] <= 180
                    and -500 <= observer['elevation'] <= 9000):
                return
            state = 'waiting-idle'
            with self.gate.hold('gps-observer'):
                if not self.safe():
                    return
                state = 'kstars-unavailable'
                native = self.native()
                if not native.idle():
                    state = 'waiting-idle'
                    return
                previous = self.last
                if previous and previous[0] == native.owner:
                    old = previous[2]
                    unchanged = abs(old['latitude']-observer['latitude']) < .001 and abs(old['longitude']-observer['longitude']) < .001 and abs(old['elevation']-observer['elevation']) < 20
                    if unchanged and self.clock()-previous[1] < 900:
                        state = 'synchronized'
                        return
                state = 'sync-unconfirmed'
                native.apply(observer)
                self.last = (native.owner, self.clock(), dict(observer))
                state = 'synchronized'
        except Exception:
            # Never log exceptions containing native location or method arguments.
            pass
        finally:
            with self.lock:
                self.state = state

    def start(self):
        def monitor():
            while True:
                self.tick()
                time.sleep(5)
        if self.thread is None:
            self.thread = threading.Thread(target=monitor, daemon=True, name='gps-kstars')
            self.thread.start()
