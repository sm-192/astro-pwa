"""Authorized GPS observer sync. No INDI, device, OS clock or session commands."""
import datetime as dt
import json
import math
import threading
import time
import xml.etree.ElementTree as ET


def focus_train_names(bus, owner):
    # Only live trains of this native session. Stored trains from other profiles
    # may not have a Focus controller; never pass their names to native getters.
    root='/KStars/Ekos/OpticalTrain'
    proxy=bus.get_object(owner,root,introspect=False)
    tree=ET.fromstring(proxy.Introspect(dbus_interface='org.freedesktop.DBus.Introspectable',timeout=2))
    children=[n.get('name','') for n in tree.findall('node')]
    if not children or len(children)>64 or any(not n.isascii() or not n.isdigit() for n in children):
        raise RuntimeError('focus-trains-unavailable')
    names=[]
    for child in children:
        train=bus.get_object(owner,root+'/'+child,introspect=False)
        name=str(train.Get('org.kde.kstars.Ekos.OpticalTrain','name',
                          dbus_interface='org.freedesktop.DBus.Properties',timeout=2))
        names.append(name)
    if not names or len(names)>64 or any(not isinstance(n,str) or not n or len(n)>128 for n in names):
        raise RuntimeError('focus-trains-unavailable')
    return names


class NativeObserver:
    def __init__(self):
        import dbus
        self.dbus = dbus
        self.bus = dbus.SessionBus()
        # Resolve only an already running application; never auto-start it.
        self.owner = str(self.bus.get_name_owner('org.kde.kstars'))
        self.root = self.bus.get_object(self.owner, '/KStars', introspect=False)

    def idle(self, *, manual_camera_train=False, focus_preview=None):
        p = self.bus.get_object(self.owner, '/KStars/Ekos', introspect=False)
        def prop(proxy, interface, name):
            return int(proxy.Get(interface, name,
                dbus_interface='org.freedesktop.DBus.Properties', timeout=2))
        states = [prop(p, 'org.kde.kstars.Ekos', k) for k in ['ekosStatus', 'indiStatus']]
        # Pending, partial connection or an error is not an idle session.
        if manual_camera_train:
            # Only the short manual focus path verifies the stationary OnStep
            # independently when it is absent from the active camera train.
            if states not in ([2, 1], [2, 2]):
                return False
        elif states not in ([0, 0], [2, 2]) or focus_preview is not None and states!=[2,2]:
            return False
        tree = ET.fromstring(p.Introspect(dbus_interface='org.freedesktop.DBus.Introspectable', timeout=2))
        children = {n.get('name') for n in tree.findall('node')}
        if manual_camera_train and not {'Mount','Scheduler','Capture','Focus'} <= children:
            return False
        allowed = {'Scheduler': {0}, 'Capture': {0, 6, 19},
                   'Focus': {0, 1, 2, 3}, 'Align': {0, 1, 2, 3},
                   'Guide': {0, 1, 2, 3, 10, 11}}
        for module, terminal in allowed.items():
            if module not in children:
                continue
            proxy = self.bus.get_object(self.owner, '/KStars/Ekos/'+module, introspect=False)
            try:
                status = prop(proxy, 'org.kde.kstars.Ekos.'+module, 'status')
            except Exception as error:
                # KStars 3.8 exports Focus.status as a getter, not a property.
                if module != 'Focus' or getattr(error, 'get_dbus_name', lambda: None)() != 'org.freedesktop.DBus.Error.UnknownProperty':
                    raise
                try:
                    status = int(proxy.status(dbus_interface='org.kde.kstars.Ekos.Focus', timeout=2))
                except Exception as method_error:
                    if getattr(method_error, 'get_dbus_name', lambda: None)() != 'org.freedesktop.DBus.Error.UnknownMethod':
                        raise
                    # Multi-train Focus exposes status(trainname) -> (enum).
                    # Check live trains, not historical profiles in SQLite.
                    for train in focus_train_names(self.bus,self.owner):
                        result = proxy.status(train, dbus_interface='org.kde.kstars.Ekos.Focus', timeout=2)
                        if not isinstance(result, (tuple, list)) or len(result)!=1 or int(result[0]) not in terminal:
                            return False
                    continue
            if status not in terminal:
                return False
        if states == [0, 0]:
            return True
        if 'Mount' in children:
            proxy = self.bus.get_object(self.owner, '/KStars/Ekos/Mount', introspect=False)
            if manual_camera_train and prop(proxy,'org.kde.kstars.Ekos.Mount','status') not in [0,4]:
                return False
            if prop(proxy, 'org.kde.kstars.Ekos.Mount', 'slewStatus') not in ([0,1,3] if manual_camera_train else [0,1]):
                return False
            try:
                if prop(proxy, 'org.kde.kstars.Ekos.Mount', 'meridianFlipStatus') != 0:
                    return False
            except Exception as error:
                if getattr(error, 'get_dbus_name', lambda: None)() != 'org.freedesktop.DBus.Error.UnknownProperty':
                    raise
                # Older Mount exports no flip property. Only genuinely idle or
                # parked native states are accepted; tracking/slewing are denied.
                if prop(proxy, 'org.kde.kstars.Ekos.Mount', 'status') not in [0, 4]:
                    return False
        return self.devices_idle(children,focus_preview)

    def devices_idle(self, modules, focus_preview=None):
        """Read actual device activity too, including captures outside Ekos."""
        indi = self.bus.get_object(self.owner, '/KStars/INDI', introspect=False)
        def read(method, *args):
            return getattr(indi, method)(*args, dbus_interface='org.kde.kstars.INDI', timeout=2)
        devices = read('getDevices')
        if len(devices) > 32:
            return False
        preview_seen=False
        for name in devices:
            properties = read('getProperties', name)
            if len(properties) > 4096:
                return False
            groups = {str(v).split('.')[1] for v in properties if str(v).startswith(str(name)+'.') and len(str(v).split('.')) == 3}
            if 'CONNECTION' not in groups:
                return False
            connected = str(read('getSwitch', name, 'CONNECTION', 'CONNECT'))
            if connected == 'Off':
                continue
            if connected != 'On':
                return False
            if 'CCD_EXPOSURE' in groups and 'Capture' not in modules:
                return False  # Cannot establish an uninitialized capture module's state.
            if 'EQUATORIAL_EOD_COORD' in groups and 'Mount' not in modules:
                return False
            preview=focus_preview is not None and str(name)==focus_preview
            if preview:
                if not {'CCD_EXPOSURE','CCD_VIDEO_STREAM'} <= groups or 'Capture' not in modules:
                    return False
                preview_seen=True
            activity = {'CCD_EXPOSURE', 'GUIDER_EXPOSURE', 'CCD_VIDEO_STREAM',
                        'EQUATORIAL_EOD_COORD', 'TELESCOPE_PARK', 'TELESCOPE_MOTION_NS',
                        'TELESCOPE_MOTION_WE', 'ABS_FOCUS_POSITION', 'REL_FOCUS_POSITION',
                        'FOCUS_TIMER', 'ABS_ROTATOR_ANGLE', 'REL_ROTATOR_ANGLE'}
            for group in groups & activity:
                allowed=('Ok','Busy') if preview and group=='CCD_VIDEO_STREAM' else ('Idle','Ok')
                if str(read('getPropertyState', name, group)) not in allowed:
                    return False
            for group, switch in [('CCD_VIDEO_STREAM', 'STREAM_ON'),
                                  ('TELESCOPE_TRACK_STATE', 'TRACK_ON'),
                                  ('TELESCOPE_MOTION_NS', 'MOTION_NORTH'),
                                  ('TELESCOPE_MOTION_NS', 'MOTION_SOUTH'),
                                  ('TELESCOPE_MOTION_WE', 'MOTION_WEST'),
                                  ('TELESCOPE_MOTION_WE', 'MOTION_EAST')]:
                expected='On' if preview and group=='CCD_VIDEO_STREAM' else 'Off'
                if group in groups and str(read('getSwitch', name, group, switch)) != expected:
                    return False
        return focus_preview is None or preview_seen

    def location(self):
        return json.loads(str(self.root.location(dbus_interface='org.kde.kstars', timeout=2)))

    def apply(self, observer):
        started = time.monotonic()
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
        if not self.idle():
            raise RuntimeError('session-active')
        local = dt.datetime.fromtimestamp(observer['utc']/1000 + time.monotonic()-started,
                                         dt.timezone.utc) + dt.timedelta(hours=offset)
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
        state = 'waiting-gps'
        try:
            observer = self.gps.observer_snapshot().get('observer')
            if not observer or observer.get('fix') != 3 or observer.get('timeSource') != 'gpsd':
                self.last = None  # Reacquisition must synchronize again, not reuse an old success.
                return
            if not all(type(observer.get(k)) in (int, float) and math.isfinite(observer[k])
                       for k in ['latitude', 'longitude', 'elevation', 'utc']):
                return
            if not (-90 <= observer['latitude'] <= 90 and -180 <= observer['longitude'] <= 180
                    and -500 <= observer['elevation'] <= 9000):
                return
            state = 'waiting-idle'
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
                actual = native.location()
                matches = all(abs(float(actual[k])-observer[k]) < t for k, t in
                              [('latitude', .001), ('longitude', .001), ('elevation', 20)])
                if unchanged and matches and self.clock()-previous[1] < 900:
                    state = 'synchronized'
                    return
            # Read-only polling does not reserve the motors. Actual changes
            # still require exclusive ownership and revalidation under it.
            with self.gate.hold('gps-observer'):
                if not self.safe():
                    state = 'waiting-idle'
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
