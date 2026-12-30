"""Native AXIS4 steps and bounded Ekos FITS focus. GET never moves/captures."""
import copy
from contextlib import closing
import secrets
import json
import math
import os
from pathlib import Path
import re
import threading
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

from camera_control import CameraError, finite, configuration
from power.client import shutting_down
from focus_watchdog import FocusLease
from focus_daylight import select_best, comparable

IFACE = 'org.kde.kstars.Ekos.Focus'
PATH = '/KStars/Ekos/Focus'
TERMINAL = {0, 1, 2, 3}


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise CameraError('invalid-focus-settings', 400)
    return value


class NativeFocus:
    """Private non-activating connection; only explicitly allowlisted calls."""
    def __init__(self):
        import dbus
        self.bus = dbus.SessionBus(private=True)
        self.owner = str(self.bus.get_name_owner('org.kde.kstars'))
        self.proxy = self.bus.get_object(self.owner, PATH, introspect=False)
        self.contract = ET.fromstring(self.proxy.Introspect(
            dbus_interface='org.freedesktop.DBus.Introspectable', timeout=2))
        for name, signature in [('camera', 's'), ('focuser', 's'), ('status', 's'),
                                ('abort', 's')]:
            found = any(m.get('name') == name and ''.join(a.get('type', '') for a in m.findall('arg')
                        if a.get('direction', 'in') == 'in') == signature
                        for i in self.contract.findall('interface') if i.get('name') == IFACE
                        for m in i.findall('method'))
            if not found:
                self.close()
                raise CameraError('focus-contract-unavailable')

    def call(self, method, *args):
        if method not in {'camera', 'focuser', 'status', 'abort'}:
            raise CameraError('method-denied', 400)
        if str(self.bus.get_name_owner('org.kde.kstars')) != self.owner:
            raise CameraError('focus-ownership-lost')
        return self.proxy.get_dbus_method(method, IFACE)(*args, timeout=3)

    def prop(self, path, iface, name):
        p = self.bus.get_object(self.owner, path, introspect=False)
        return p.Get(iface, name, dbus_interface='org.freedesktop.DBus.Properties', timeout=2)

    def trains(self):
        if int(self.prop('/KStars/Ekos', 'org.kde.kstars.Ekos', 'ekosStatus')) != 2:
            raise CameraError('ekos-not-ready')
        root = self.bus.get_object(self.owner, '/KStars/Ekos/OpticalTrain', introspect=False)
        tree = ET.fromstring(root.Introspect(dbus_interface='org.freedesktop.DBus.Introspectable', timeout=2))
        children = [n.get('name', '') for n in tree.findall('node')]
        if len(children) > 32 or any(not re.fullmatch(r'\d+', n) for n in children):
            raise CameraError('focus-train-unavailable')
        result = []
        for child in children:
            path = '/KStars/Ekos/OpticalTrain/' + child
            data = {k: str(self.prop(path, 'org.kde.kstars.Ekos.OpticalTrain', k))
                    for k in ['name', 'camera', 'focuser']}
            if not data['name'] or len(data['name']) > 128:
                continue
            if data['focuser'] in ['', '--']:
                continue
            result.append(dict(id=child, **data))
        return result

    def state(self, train):
        value = self.call('status', train)
        if not isinstance(value, (tuple, list)) or len(value) != 1:
            raise CameraError('focus-state-unknown')
        return int(value[0])

    def idle(self, preview=None, standalone=None):
        from gps_kstars import NativeObserver
        observer=NativeObserver()
        if observer.owner!=self.owner:raise CameraError('focus-ownership-lost')
        if observer.idle(focus_preview=preview):return
        # GPS and SkySafari can remain pending on the shared server. Require
        # the actual native primary train, stationary driver and idle modules.
        from ekos_session import SessionBus,profiles
        bus=SessionBus();bus.bind()
        if bus.owner!=self.owner or bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','indiStatus')!='1':
            raise CameraError('equipment-operation-active')
        record=bus.active_camera_record(profiles())
        primary=next((t for t in self.trains() if t['id']==record['trainId']),None)
        if not record['attachOnly'] or not primary or primary['focuser']!='LX200 OnStep' or preview and primary['camera']!=preview:
            raise CameraError('focus-train-unavailable')
        if standalone and not preview:
            if (primary['focuser']!=standalone or bus.verify_attached_mount(camera=True)!=standalone or
                    not observer.idle(manual_camera_train=True)):
                raise CameraError('equipment-operation-active')
            return
        if bus.indi('getSwitch',primary['camera'],'CONNECTION','CONNECT')!='On' or bus._run([self.owner,
                '/KStars/Ekos/Capture','org.kde.kstars.Ekos.Capture.findCameraPosition',primary['name'],'false'])!='0':
            raise CameraError('focus-camera-unavailable')
        if bus.prop('/KStars/Ekos/Mount','org.kde.kstars.Ekos.Mount','slewStatus') not in ['0','1'] or not observer.idle(manual_camera_train=True,focus_preview=preview):
            raise CameraError('equipment-operation-active')

    def manual_idle(self, name, preview=None):
        from ekos_session import SessionBus, profiles
        from gps_kstars import NativeObserver
        bus=SessionBus();bus.bind()
        if bus.owner!=self.owner:raise CameraError('focus-ownership-lost')
        record=bus.active_camera_record(profiles())
        if record['attachOnly'] or self.trains():raise CameraError('focus-train-unavailable')
        camera=record['expectedCamera']
        if preview and preview!=camera or bus.indi('getSwitch',camera,'CONNECTION','CONNECT')!='On':
            raise CameraError('focus-camera-unavailable')
        # Guard native getters until the active Capture widget exists.
        train=bus.active_capture_trains()
        if len(train)!=1 or train[0][1]!=camera or bus._run([self.owner,'/KStars/Ekos/Capture',
                'org.kde.kstars.Ekos.Capture.findCameraPosition',train[0][0],'false'])!='0':
            raise CameraError('capture-train-unavailable')
        observer=NativeObserver()
        if observer.owner!=self.owner or not observer.idle(manual_camera_train=True,focus_preview=preview):
            raise CameraError('equipment-operation-active')
        if bus.verify_attached_mount(camera=True)!=name:
            raise CameraError('focus-device-unavailable')

    def assign_camera(self, train, camera):
        path = '/KStars/Ekos/OpticalTrain/'+train['id']
        proxy = self.bus.get_object(self.owner, path, introspect=False)
        if not proxy.setCamera(camera, dbus_interface='org.kde.kstars.Ekos.OpticalTrain', timeout=3):
            raise CameraError('focus-settings-unconfirmed')
        if str(self.prop(path, 'org.kde.kstars.Ekos.OpticalTrain', 'camera')) != camera:
            raise CameraError('focus-settings-unconfirmed')

    def close(self):
        self.bus.close()


class FocusController:
    def __init__(self, gate, camera, channel, native=NativeFocus, settings=None, lease=FocusLease, analysis=None):
        self.gate, self.camera, self.channel, self.native = gate, camera, channel, native
        self.lease = lease
        self.analysis = analysis
        self.capture_run = None
        self.mode = 'stars'
        self.observer = None
        self.native_owner = self.train_name = None
        self.path = Path(settings or Path.home()/'astro-pwa/run/focus-settings.json')
        self.marker = self.path.with_name('focus-active.flag')
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.hold_deadline = 0
        self.hold_sequence = 0
        self.active = False
        self.direct_job = False
        self.state, self.error, self.result = 'idle', None, None
        self.samples, self.requests = [], {}
        self.job = None
        self.reference_lock = threading.Lock()
        self.reference_key = self.reference = None
        self.pending_relative = None
        self.config = None
        try:
            value = json.loads(self.path.read_text())
            self.config = self.validate(value)
        except (OSError, ValueError, TypeError, CameraError):
            pass
        if self.marker.exists():
            self.error = 'focus-stop-unconfirmed'

    @staticmethod
    def validate(body):
        keys = {'train', 'focuser', 'camera', 'minimum', 'maximum', 'step', 'travel', 'fine', 'tolerance', 'micronsPerStep'}
        if not isinstance(body, dict) or set(body) != keys:
            raise CameraError('invalid-focus-settings', 400)
        value = dict(body)
        for k in ['train', 'focuser', 'camera']:
            if not isinstance(value[k], str) or not value[k] or len(value[k]) > 128 or any(ord(c) < 32 for c in value[k]):
                raise CameraError('invalid-focus-settings', 400)
        for k in ['minimum', 'maximum']:
            integer(value[k], 0, 10000000)
        integer(value['step'], 2, 25)
        integer(value['travel'], 4, 100)
        integer(value['fine'], 1, value['step']//2)
        if value['travel'] % value['step'] or not 2 <= value['travel']//value['step'] <= 4:
            raise CameraError('invalid-focus-settings', 400)
        if type(value['micronsPerStep']) not in (int,float) or not .001 <= value['micronsPerStep'] <= 1000:
            raise CameraError('invalid-focus-settings', 400)
        try:
            value['tolerance'] = finite(value['tolerance'], .1, 20)
        except (TypeError, ValueError):
            raise CameraError('invalid-focus-settings', 400) from None
        if not value['minimum'] < value['maximum'] or value['step'] >= value['travel'] or 2*value['travel'] > value['maximum']-value['minimum']:
            raise CameraError('invalid-focus-settings', 400)
        return value

    def hardware(self, name=None):
        vectors = self.channel.inventory(wait_seconds=2, fresh=True)
        names = [n for (n, p), v in vectors.items() if p == 'DRIVER_INFO'
                 and v['values'].get('DRIVER_EXEC') == 'indi_lx200_OnStep']
        if len(names) != 1 or name is not None and names[0] != name:
            raise CameraError('focus-device-unavailable')
        name = names[0]
        def group(p):
            return vectors.get((name, p), dict(values={}, state=None))
        if group('CONNECTION')['values'].get('CONNECT') != 'On' or group('ASTROBERRY_POLLING')['values'].get('STATE', 'ready') != 'ready':
            raise CameraError('focus-device-unavailable')
        if group('SIMULATION')['values'].get('ENABLE') == 'On':
            raise CameraError('simulator-not-allowed')
        position = group('ABS_FOCUS_POSITION')
        steps = group('ASTROBERRY_FOCUS')
        ack = group('ASTROBERRY_FOCUS_MOVE')
        if ('ABORT' not in group('FOCUS_ABORT_MOTION')['values'] or
                position['state'] not in ('Idle','Ok','Busy') or steps['state'] not in ('Ok','Busy') or
                ack['state'] not in ('Idle','Busy','Ok','Alert')):
            raise CameraError('focus-resolution-unavailable')
        try:
            def read(key, low=0, high=10000000):
                v = float(steps['values'][key])
                if not v.is_integer() or not low <= v <= high:
                    raise ValueError()
                return int(v)
            unit = float(steps['values']['UM_PER_STEP'])
            if not .001 <= unit <= 1000:
                raise ValueError()
            minimum = read('MINIMUM')
            maximum = read('MAXIMUM', minimum+1)
            at = read('POSITION', minimum, maximum)
            session = read('SESSION', 1, 10**13)
            stamp = read('STAMP', 1, 10**13)
            if not -100 <= time.monotonic()*1000-stamp <= 10000:
                raise ValueError()
            rate = read('RATE',1,5)
            token = int(float(ack['values']['TOKEN']))
        except (KeyError, ValueError, OverflowError, TypeError):
            raise CameraError('focus-resolution-unavailable') from None
        moving = any(v['state']=='Busy' for v in [position,group('REL_FOCUS_POSITION'),steps,ack])
        key = (name,session,unit,minimum,maximum)
        with self.reference_lock:
            if self.reference_key != key:
                self.reference_key, self.reference = key, at
            relative = at-self.reference if self.pending_relative is None else self.pending_relative
        conflict = any(v['state'] == 'Busy' for (n, p), v in vectors.items()
                       if p in ['CCD_EXPOSURE', 'ABS_ROTATOR_ANGLE', 'EQUATORIAL_EOD_COORD'])
        conflict |= any(group(p)['values'].get(k) == 'On' for p, k in [
            ('TELESCOPE_MOTION_NS', 'MOTION_NORTH'), ('TELESCOPE_MOTION_NS', 'MOTION_SOUTH'),
            ('TELESCOPE_MOTION_WE', 'MOTION_WEST'), ('TELESCOPE_MOTION_WE', 'MOTION_EAST')])
        cameras = [n for (n, p), v in vectors.items() if p == 'CCD_EXPOSURE'
                   and vectors.get((n, 'CONNECTION'), {}).get('values', {}).get('CONNECT') == 'On'
                   and 'simulator' not in n.lower()
                   and 'simulator' not in vectors.get((n, 'DRIVER_INFO'), {}).get('values', {}).get('DRIVER_EXEC', '').lower()]
        mid = group('Foc1Rate')
        # The driver only publishes a valid step sample after its read-only
        # checks. Mid additionally needs the dedicated switch and idle guards.
        can_center = (mid['state'] in ('Idle','Ok')
                      and mid['values'].get('Focus1_2') == 'Off' and mid['values'].get('Focus1_0') == 'Off'
                      and group('Compensation T°')['values'].get('Off') == 'On'
                      and group('TELESCOPE_TRACK_STATE')['values'].get('TRACK_ON') == 'Off')
        limits = self.config
        auto_center = (can_center and maximum-minimum >= 600 and
                       (not limits or (limits['minimum'],limits['maximum']) == (minimum,maximum)))
        # Independent of the Ekos Focus module. Require positive idle
        # telemetry for the shared controller, including both motion axes.
        idle_states = ('Idle', 'Ok')
        direct_idle = (
            group('CONNECTION')['state']=='Ok' and
            group('ASTROBERRY_POLLING')['values'].get('STATE')=='ready' and
            all(group(p)['state'] in idle_states for p in (
                'TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE','TELESCOPE_TRACK_STATE',
                'EQUATORIAL_EOD_COORD','TELESCOPE_PARK','TELESCOPE_HOME')) and
            group('TELESCOPE_TRACK_STATE')['values'].get('TRACK_ON')=='Off' and
            all(group('TELESCOPE_MOTION_'+axis)['values'].get('MOTION_'+direction)=='Off'
                for axis, direction in [('NS','NORTH'),('NS','SOUTH'),('WE','WEST'),('WE','EAST')]) and
            not conflict and not moving and
            all(v['state'] in idle_states and v['values'].get('STREAM_ON','Off')=='Off'
                for (_,p),v in vectors.items() if p in ('CCD_EXPOSURE','CCD_VIDEO_STREAM',
                    'ABS_ROTATOR_ANGLE','REL_FOCUS_POSITION','FOCUS_ABORT_MOTION')))
        return dict(focuser=name, directIdle=direct_idle, autoCenter=auto_center, position=at, minimum=minimum, maximum=maximum, moving=moving,
                    canCenter=can_center, centerState=mid['state'],
                    relative=relative, session=session, micronsPerStep=unit, rate=rate, stamp=stamp,
                    token=token, acknowledgement=ack['state'],
                    conflict=bool(conflict), cameras=cameras)

    def direct_manual(self, hw):
        if not hw.get('directIdle'):
            return False
        try:
            if self.idle(True) is not None:
                return False
            import dbus
            with closing(dbus.SessionBus(private=True)) as bus:
                if not bus.name_has_owner('org.kde.kstars'):
                    return True
                owner = bus.get_name_owner('org.kde.kstars')
                def read(suffix, key):
                    obj = bus.get_object(owner, '/KStars/Ekos'+suffix, introspect=False)
                    return int(obj.Get('org.kde.kstars.Ekos'+suffix.replace('/','.'), key,
                                       dbus_interface='org.freedesktop.DBus.Properties', timeout=1))
                return (read('', 'ekosStatus') in (0,3) and read('/Scheduler','status')==0
                        and bus.get_name_owner('org.kde.kstars')==owner)
        except Exception:
            return False

    def snapshot(self):
        # Never initialize a train, connect a device, take an image, or reuse cached readiness.
        hardware, trains, error, train_error = None, [], None, None
        try:
            hardware = self.hardware()
        except Exception as e:
            error = e.code if isinstance(e, CameraError) else 'focus-unavailable'
        if hardware is not None:
            # A missing camera can prevent Ekos startup while INDI still
            # reports the axis. Keep that reading, never infer train readiness.
            try:
                with closing(self.native()) as native:
                    trains = native.trains()
            except Exception as e:
                train_error = e.code if isinstance(e, CameraError) else 'focus-unavailable'
                if not (self.active and self.direct_job) and not self.direct_manual(hardware):
                    hardware = dict(hardware,canCenter=False,autoCenter=False)
                else:
                    hardware = dict(hardware,directManual=True)
        with self.lock:
            return dict(schemaVersion=2, source='ekos-focus', simulated=False,
                        state=self.state, active=self.active,
                        error=self.error or (None if self.result and (self.mode == 'daylight' or self.result.get('savedImage')) and not self.active else error),
                        connectionError=error, trainError=train_error,
                        hardware=hardware, trains=trains, settings=copy.deepcopy(self.config),
                        samples=copy.deepcopy(self.samples), result=copy.deepcopy(self.result), job=self.job, mode=self.mode)

    def send(self, name, group, values, kind='Switch'):
        xml = '<new'+kind+'Vector device='+quoteattr(name)+' name='+quoteattr(group)+'>'
        xml += ''.join('<one'+kind+' name='+quoteattr(k)+'>'+str(v)+'</one'+kind+'>' for k, v in values.items())
        self.channel.send(xml+'</new'+kind+'Vector>', cancel=self.cancel if group in ('ASTROBERRY_FOCUS_MOVE','Foc1Rate') else None)

    def mark_active(self):
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as file:
            file.write('active\n')
            file.flush()
            os.fsync(file.fileno())

    # A delayed start alone must never move the lens. The browser must still
    # own the gesture and renew it after the server acknowledges its job.
    HOLD_SECONDS = .55

    def end_hold(self):
        self.hold_deadline = 0
        self.cancel.set()
        if self.state == 'moving':
            self.send(self.active_name, 'FOCUS_ABORT_MOTION', dict(ABORT='On'))

    def watch_hold(self, job):
        while True:
            with self.lock:
                if not self.active or self.job != job or self.cancel.is_set():
                    return
                remaining = self.hold_deadline - time.monotonic()
                if remaining <= 0:
                    self.end_hold()
                    return
            if self.cancel.wait(remaining):
                return

    def gesture(self, action, body):
        with self.lock:
            if not self.active or not self.hold_deadline or self.job != body['job'] or self.cancel.is_set():
                if action == 'release':
                    return dict(accepted=True)
                raise CameraError('focus-hold-ended')
            now = time.monotonic()
            if action == 'release' or now >= self.hold_deadline:
                self.end_hold()
                if action == 'renew':
                    raise CameraError('focus-hold-ended')
            else:
                if type(body['sequence']) is not int or body['sequence'] != self.hold_sequence + 1:
                    raise CameraError('invalid-request', 400)
                self.hold_sequence += 1
                self.hold_deadline = now + self.HOLD_SECONDS
            return dict(accepted=True)

    def command(self, action, body):
        if not isinstance(body, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}', str(body.get('requestId', ''))):
            raise CameraError('invalid-request', 400)
        if action in ('renew','release'):
            if set(body) != ({'requestId','job','sequence'} if action == 'renew' else {'requestId','job'}):
                raise CameraError('invalid-request',400)
            return self.gesture(action, body)
        analyze = action in ('day-analyze','star-analyze')
        if not analyze and action not in ['hold', 'configure', 'zero', 'recenter', 'jog', 'nudge', 'measure', 'start', 'stop', 'day-measure', 'day-start']:
            raise CameraError('action-denied', 404)
        expected = {'requestId'} | ({'settings'} if action == 'configure' else {'direction', 'steps'} if action in ['jog','nudge'] else {'path', 'roi'} if analyze else {'settings', 'roi'} if action in ('start','measure','day-start','day-measure') else set())
        if action != 'stop' and not analyze:
            expected |= {'session'}
        if action == 'hold':
            expected |= {'direction'}
        if action == 'recenter':
            expected |= {'position','confirmCenter'}
        if set(body) != expected:
            raise CameraError('invalid-request', 400)
        with self.lock:
            key = body['requestId']
            if key in self.requests:
                if self.requests[key] != (action,body):
                    raise CameraError('request-id-reused', 400)
                return dict(accepted=True, job=key)
            if action == 'stop':
                self.cancel.set()
                if self.active:
                    # The owning worker verifies the stop and clears its marker.
                    name=self.active_name
                    self.send(name, 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                else:
                    # Stop is also available for a manually initiated native focus movement.
                    hw = self.hardware()
                    self.send(hw['focuser'], 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                    try:
                        self.confirm_stop(hw['focuser'], hw['session'])
                    except Exception:
                        self.error = 'focus-stop-unconfirmed'
                        raise CameraError(self.error) from None
                    if self.direct_manual(self.hardware(hw['focuser'])):
                        self.marker.unlink(missing_ok=True)
                        self.error = None
                        return dict(accepted=True, job=self.job)
                    native = self.native()
                    try:
                        stream=self.idle(True)
                        preview=stream[1][1] if stream else None
                        if stream and stream[1][0]!=native.owner:raise CameraError('focus-preview-unavailable')
                        if not self.config and not native.trains():
                            native.manual_idle(hw['focuser'],preview)
                        elif preview:native.idle(preview)
                        elif not hw['cameras']:native.idle(standalone=hw['focuser'])
                        else:native.idle()
                    finally:
                        native.close()
                    self.marker.unlink(missing_ok=True)
                    self.error = None
                return dict(accepted=True, job=self.job)
            if analyze:
                if self.active or not self.analysis:
                    raise CameraError('focus-operation-active')
                # Read-only pixels; no train, camera connection or motor calibration needed.
                result = self.analysis.analyze(body['path'], body['roi'], stars=action=='star-analyze')
                self.result = dict(result, savedImage=True)
                self.mode = 'stars' if action=='star-analyze' else 'daylight'
                self.samples = []
                if self.error != 'focus-stop-unconfirmed':
                    self.error = None
                self.state = 'complete'
                return dict(accepted=True, result=result)
            self.gate.check('focus')
            if self.error == 'focus-stop-unconfirmed':
                raise CameraError('focus-stop-unconfirmed')
            if self.active:
                raise CameraError('focus-operation-active')
            observed = self.hardware()
            if type(body['session']) is not int or body['session'] != observed['session']:
                raise CameraError('focus-ownership-lost')
            if action == 'zero':
                if observed['moving'] or observed['conflict']:
                    raise CameraError('equipment-operation-active')
                with self.reference_lock:
                    self.reference = observed['position']
                self.samples, self.result, self.error = [], None, None
                self.requests[key] = (action,copy.deepcopy(body))
                while len(self.requests)>64:
                    self.requests.pop(next(iter(self.requests)))
                return dict(accepted=True)
            if action == 'configure':
                value = self.validate(body['settings'])
                hw = self.hardware(value['focuser'])
                if hw['moving'] or hw['conflict']:
                    raise CameraError('equipment-operation-active')
                if value['micronsPerStep'] != hw['micronsPerStep'] or value['minimum'] < hw['minimum'] or value['maximum'] > hw['maximum']:
                    raise CameraError('focus-limit-exceeded')
                with self.gate.hold('focus-settings'):
                    self.idle()
                    native = self.native()
                    try:
                        native.idle()
                        train = next((t for t in native.trains() if t['id'] == value['train'] and t['focuser'] == value['focuser']), None)
                        if not train:
                            raise CameraError('focus-train-unavailable')
                        if value['camera'] not in ['', '--'] and value['camera'] != train['camera']:
                            if value['camera'] not in hw['cameras']:
                                raise CameraError('focus-camera-unavailable')
                            # Explicit profile setting, through its native API, never a DB write.
                            native.assign_camera(train, value['camera'])
                    finally:
                        native.close()
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = self.path.with_suffix('.tmp')
                    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(fd, 'w') as file:
                        json.dump(value, file)
                        file.flush()
                        os.fsync(file.fileno())
                    os.replace(temporary, self.path)
                    self.config = value
                return dict(accepted=True)
            config=copy.deepcopy(self.config)
            direct = action in ('nudge','jog','hold','recenter') and self.direct_manual(observed)
            if action=='recenter':
                if body['confirmCenter'] is not True or type(body['position']) is not int or body['position']!=observed['position']:
                    raise CameraError('focus-center-confirmation',400)
                self.check_center(observed,config)
            if action=='nudge' or (action in ('recenter','hold') and not config):
                if action=='nudge':
                    if config:raise CameraError('invalid-focus-settings',400)
                    integer(body['steps'],1,300)
                hw=self.hardware()
                native=None if direct else self.native()
                try:
                    trains=[] if direct else native.trains()
                    if len(trains)>1:
                        from ekos_session import SessionBus,profiles
                        bus=SessionBus();bus.bind()
                        if bus.owner!=native.owner:raise CameraError('focus-ownership-lost')
                        primary=bus.active_camera_record(profiles())['trainId']
                        trains=[t for t in trains if t['id']==primary]
                        if not trains:raise CameraError('focus-train-unavailable')
                finally:
                    if native:native.close()
                if len(trains)>1 or trains and trains[0]['focuser']!=hw['focuser']:raise CameraError('focus-train-unavailable')
                t=trains[0] if trains else dict(id=None,focuser=hw['focuser'],camera=None)
                # Controller limits only; not a saved or inferred lens calibration.
                config=dict(train=t['id'],focuser=t['focuser'],camera=t['camera'],minimum=hw['minimum'],micronsPerStep=hw['micronsPerStep'],
                            maximum=hw['maximum'],step=1,travel=2,tolerance=5)
            if not config:
                raise CameraError('focus-calibration-required')
            if config['micronsPerStep'] != observed['micronsPerStep']:
                raise CameraError('focus-scale-changed')
            config['session'] = observed['session']
            config['direct'] = direct
            config['expected'] = observed['position']
            if action in ['jog','nudge','hold']:
                if body['direction'] not in ['in', 'out']:
                    raise CameraError('invalid-focus-direction', 400)
                if action != 'hold':
                    integer(body['steps'], 1, 300)
            if action in ['day-measure', 'day-start', 'measure', 'start']:
                if not self.analysis or not isinstance(body['settings'], dict) or type(body['roi']) not in [int, float] or body['roi'] not in [.25, .5, .8]:
                    raise CameraError('invalid-focus-settings', 400)
                try:
                    finite(body['settings']['exposure'], .00001, 10)
                except (KeyError, TypeError, ValueError):
                    raise CameraError('invalid-focus-settings', 400) from None
            self.active_name = config['focuser']
            self.direct_job = direct
            self.cancel.clear()
            self.active, self.state, self.error, self.result = True, 'preparing', None, None
            self.samples, self.job = [], key
            self.hold_sequence = 0
            self.hold_deadline = 0
            if action == 'hold':
                self.hold_deadline = time.monotonic() + self.HOLD_SECONDS
                threading.Thread(target=self.watch_hold, args=(key,), daemon=True, name='focus-heartbeat').start()
            self.capture_run = None
            self.mode = 'daylight' if action.startswith('day-') else 'stars'
            self.requests[key] = (action,copy.deepcopy(body))
            while len(self.requests) > 64:
                self.requests.pop(next(iter(self.requests)))
            threading.Thread(target=self.run, args=(action, copy.deepcopy(body), config),
                             daemon=True, name='pwa-focus').start()
            return dict(accepted=True, job=key)

    def idle(self, manual=False):
        with self.camera.lock:
            return self._idle_locked(manual)

    def _idle_locked(self, manual):
        if self.camera.pending or self.camera.run and not self.camera.run.get('finished'):
            raise CameraError('camera-operation-active')
        receiver=self.camera.live
        if receiver is None:return None
        if not manual:raise CameraError('camera-operation-active')
        owner=self.camera.live_owner
        if not owner or not receiver.active or receiver.error or owner[1]!=receiver.device or self.camera.arm!=dict(owner=owner[0],camera=owner[1]):
            raise CameraError('focus-preview-unavailable')
        age=receiver.frame_age()
        if age is None or not 0<=age<5000:raise CameraError('focus-preview-unavailable')
        return receiver,owner

    def run(self, action, body, config):
        try:
            with self.gate.hold('focus-'+body['requestId']):
                self.run_owned(action, body, config)
        except Exception as error:
            with self.lock:
                self.error = error.code if isinstance(error, CameraError) else 'focus-response-uncertain'
                self.state, self.active = 'error', False

    def run_owned(self, action, body, config):
        native = None
        lease = None
        issued = False
        name = config['focuser']
        try:
            manual=action in ('jog','nudge','hold','recenter')
            stream=self.idle(manual)
            preview=stream[1][1] if stream else None
            hw = self.hardware(name)
            if hw['moving'] or hw['conflict']:
                raise CameraError('equipment-operation-active')
            self.verify_position(config, hw)
            if config['minimum']<hw['minimum'] or config['maximum'] > hw['maximum'] or not config['minimum'] <= hw['position'] <= config['maximum']:
                raise CameraError('focus-limit-exceeded')
            direct = manual and config.get('direct',False)
            if direct:
                if stream or not self.direct_manual(hw):
                    raise CameraError('equipment-operation-active')
            else:
                native = self.native()
                if stream and (native.owner!=stream[1][0] or preview not in hw['cameras']):
                    raise CameraError('focus-preview-unavailable')
                if manual and config['train'] is None:
                    if preview:native.manual_idle(name,preview)
                    else:native.manual_idle(name)
                    self.native_owner,self.train_name=native.owner,None
                else:
                    if preview:native.idle(preview)
                    elif manual and not hw['cameras']:native.idle(standalone=name)
                    else:native.idle()
                    trains = native.trains()
                    train = next((t for t in trains if t['id'] == config['train'] and t['focuser'] == name), None)
                    if not train or native.state(train['name']) not in TERMINAL:
                        raise CameraError('focus-train-unavailable')
                    if preview and (train['camera']!=preview or config['camera']!=preview):
                        raise CameraError('focus-preview-unavailable')
                    self.native_owner, self.train_name = native.owner, train['name']
                if int(native.prop('/KStars/Ekos/Scheduler', 'org.kde.kstars.Ekos.Scheduler', 'status')) != 0:
                    raise CameraError('scheduler-not-idle')
            if self.cancel.is_set() or shutting_down():
                raise CameraError('cancelled')
            if action=='recenter':
                current = self.hardware(name)
                self.verify_position(config,current)
                self.check_center(current,config)
                if direct and not self.direct_manual(current):
                    raise CameraError('equipment-operation-active')
                if self.idle(True)!=stream:
                    raise CameraError('focus-preview-unavailable')
                self.state='recentering'
                self.recenter(config,current)
                self.state='complete'
                return
            if action in ['day-measure', 'day-start', 'measure', 'start']:
                if config['camera'] not in hw['cameras'] or body['settings'].get('camera') != config['camera']:
                    raise CameraError('focus-camera-unavailable')
                if train['camera'] != config['camera']:
                    raise CameraError('focus-camera-unavailable')
                self.preflight_camera(body, config)
                self.search_deadline = time.monotonic()+1750
                self.observer = native
                lease = self.lease(name, 1805)
                self.mark_active()
                issued = True
                self.day_run(action, body, config, hw)
                issued = False
                self.state = 'complete'
                return
            if action == 'hold':
                while not self.hold_sequence:
                    if self.cancel.wait(.015) or time.monotonic() >= self.hold_deadline:
                        raise CameraError('cancelled')
            while action in ['jog','nudge','hold']:
                hw=self.hardware(name)
                if direct and not self.direct_manual(hw):
                    raise CameraError('equipment-operation-active')
                if hw['moving'] or hw['conflict'] or not config['minimum']<=hw['position']<=config['maximum']:
                    raise CameraError('equipment-operation-active')
                sign = 1 if body['direction'] == 'out' else -1
                limit = config['maximum'] if sign > 0 else config['minimum']
                # Move away from an end without changing coordinates. Only a
                # manual request toward a nearby controller limit needs Mid.
                if hw.get('autoCenter') and abs(limit-hw['position']) < 300:
                    self.check_center(hw, config)
                    if self.idle(True) != stream:
                        raise CameraError('focus-preview-unavailable')
                    if action == 'hold' and time.monotonic() >= self.hold_deadline:
                        raise CameraError('cancelled')
                    self.state = 'recentering'
                    self.recenter(config, hw, automatic=True)
                    # A gesture must still be held after the origin changed.
                    if action == 'hold':
                        sequence = self.hold_sequence
                        while self.hold_sequence == sequence:
                            if self.cancel.wait(.015) or time.monotonic() >= self.hold_deadline:
                                raise CameraError('cancelled')
                    hw = self.hardware(name)
                    self.verify_position(config, hw)
                    if direct and not self.direct_manual(hw):
                        raise CameraError('equipment-operation-active')
                    if not hw['canCenter']:
                        raise CameraError('focus-center-unavailable')
                if action == 'hold':
                    if hw['position'] == limit:
                        self.state = 'complete'
                        return
                    steps = min(150, abs(limit - hw['position']))
                else:
                    steps = body['steps']
                target = hw['position'] + steps * sign
                if not config['minimum'] <= target <= min(config['maximum'], hw['maximum']):
                    raise CameraError('focus-limit-exceeded')
                # Acquire the camera lock before starting the short watchdog.
                # Never spend its deadline waiting for a telemetry poll.
                with self.camera.lock:
                    if self._idle_locked(True)!=stream:
                        raise CameraError('focus-preview-unavailable')
                    if not issued:
                        self.mark_active()
                    lease = self.lease(name, 32)
                    if self.cancel.is_set() or shutting_down():
                        raise CameraError('cancelled')
                    if stream:self.camera.focus_preview=stream
                    if action == 'hold' and time.monotonic() >= self.hold_deadline:
                        raise CameraError('cancelled')
                    self.state = 'moving'
                    issued = True  # An uncertain write must still be followed by STOP.
                    token = self.dispatch(config, hw, target)
                self.wait_target(config, target, token, stream)
                if action == 'hold' and target != limit:
                    lease.complete()
                    lease = None
                    if self.cancel.is_set():
                        raise CameraError('cancelled')
                    continue
                self.state = 'complete'
                issued = False
                return
        except Exception as error:
            self.error = error.code if isinstance(error, CameraError) else 'focus-response-uncertain'
            self.state = 'cancelled' if self.error == 'cancelled' else 'error'
        finally:
            if action in ['day-measure', 'day-start', 'measure', 'start'] and self.capture_run:
                try:
                    run = self.camera.run
                    if run and run.get('id') == self.capture_run and not run.get('finished'):
                        self.camera.command('abort', dict(requestId='focus-abort-'+body['requestId'], camera=config['camera']))
                except Exception:
                    self.error, self.state = 'focus-stop-unconfirmed', 'error'
            if issued:
                try:
                    self.send(name, 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                    self.confirm_stop(name,config['session'])
                except Exception:
                    self.error, self.state = 'focus-stop-unconfirmed', 'error'
            if action == 'hold' and self.state == 'cancelled':
                self.error, self.state = None, 'idle'
            if action in ('jog','nudge','hold'):
                self.camera.focus_preview=None
            self.observer = None
            if native:
                try:
                    native.close()
                except Exception:
                    pass
            if lease:
                if self.error == 'focus-stop-unconfirmed':
                    lease.abandon()
                else:
                    lease.complete()
            if self.error != 'focus-stop-unconfirmed':
                try:
                    self.marker.unlink(missing_ok=True)
                except OSError:
                    self.error, self.state = 'focus-stop-unconfirmed', 'error'
            with self.lock:
                self.active = False

    @staticmethod
    def check_center(hw, config):
        if not hw['canCenter'] or hw['moving'] or hw['conflict']:
            raise CameraError('focus-center-unavailable')
        if config and (config['minimum']!=hw['minimum'] or config['maximum']!=hw['maximum']):
            raise CameraError('focus-custom-limits')
        # Only offer this change near a numerical end, never as a routine zero.
        if min(hw['position']-hw['minimum'], hw['maximum']-hw['position'])>=300:
            raise CameraError('focus-center-unavailable')

    def recenter(self,config,hw,automatic=False):
        # INDI 1.26 Mid writes :FH# once. No ACK from OnStep, so require
        # fresh stationary readback. Never send a goto, zero, or home seek.
        middle=(hw['minimum']+hw['maximum']+1)//2
        if not hw['minimum']<middle<hw['maximum'] or middle==hw['position']:
            raise CameraError('focus-center-unavailable')
        self.verify_position(config,hw)
        relative = hw['relative'] if automatic else 0
        with self.reference_lock:
            self.pending_relative = relative
        try:
            self.send(config['focuser'],'Foc1Rate',dict(Focus1_0='Off',Focus1_2='On'))
            self.confirm_center(hw, middle)
            with self.reference_lock:
                self.reference = middle - relative
            config['expected'] = middle
            if not automatic:
                self.result=dict(quality='recentered',position=middle)
        except Exception:
            # Don't display a possibly shifted coordinate as physical travel.
            with self.reference_lock:
                self.reference_key = None
            raise
        finally:
            with self.reference_lock:
                self.pending_relative = None
        if self.cancel.is_set() or shutting_down():
            raise CameraError('cancelled')

    def confirm_center(self,hw,middle):
        # Once Mid was sent, finish reading the origin even if the finger
        # was lifted. Cancellation still prevents any further movement.
        sent=time.monotonic()
        while time.monotonic()-sent<8:
            if shutting_down():
                raise CameraError('cancelled')
            time.sleep(.12)
            now=self.hardware(hw['focuser'])
            if (now['moving'] or now['conflict'] or not now['canCenter'] or
                    any(now[k]!=hw[k] for k in ('session','micronsPerStep','minimum','maximum','token'))):
                break
            if now['stamp']<=sent*1000 or now['centerState']!='Ok':
                continue
            if now['position']==middle:
                return
            if now['position']!=hw['position']:
                break
        raise CameraError('focus-center-unconfirmed')

    def confirm_stop(self, name, session):
        # Wait for a new controller poll, not just a cached idle from before STOP.
        sent = time.monotonic()
        while time.monotonic()-sent < 8:
            hw = self.hardware(name)
            if hw['session'] != session:
                break
            if not hw['moving'] and not hw['conflict'] and hw['stamp']>sent*1000:
                return
            time.sleep(.12)
        raise CameraError('focus-stop-unconfirmed')

    def verify_position(self, config, hw, moving=False):
        if (hw['session'] != config['session'] or hw['micronsPerStep'] != config['micronsPerStep']
                or hw['minimum'] > config['minimum'] or hw['maximum'] < config['maximum']):
            raise CameraError('focus-ownership-lost')
        if hw['conflict'] or not moving and (hw['moving'] or hw['position'] != config['expected']):
            raise CameraError('focus-position-uncertain')
        if self.cancel.is_set() or shutting_down():
            raise CameraError('cancelled')
        if self.observer and time.monotonic() >= self.search_deadline:
            raise CameraError('focus-timeout')

    def dispatch(self, config, hw, target):
        self.verify_position(config, hw)
        if not config['minimum'] <= target <= config['maximum'] or not 1 <= abs(target-hw['position']) <= 300:
            raise CameraError('focus-limit-exceeded')
        token = secrets.randbelow(2**31-1)+1
        self.send(config['focuser'], 'ASTROBERRY_FOCUS_MOVE',
                  dict(FROM=hw['position'], TARGET=target, SESSION=hw['session'], TOKEN=token), 'Number')
        return token

    def wait_target(self, config, target, token, stream=None):
        deadline = time.monotonic()+30
        acknowledged = False
        while time.monotonic()<deadline:
            if self.cancel.wait(.12) or shutting_down():
                raise CameraError('cancelled')
            hw = self.hardware(config['focuser'])
            self.verify_position(config, hw, moving=True)
            if stream and self.idle(True) != stream:
                raise CameraError('focus-preview-unavailable')
            if hw['token'] != token:
                if acknowledged:
                    raise CameraError('focus-ownership-lost')
                continue
            acknowledged = True
            if hw['acknowledgement']=='Alert':
                if not hw['moving'] and hw['position']==target:
                    raise CameraError('focus-ack-conflict')
                raise CameraError('focus-command-rejected')
            if hw['acknowledgement']=='Ok' and not hw['moving']:
                if hw['position']!=target:
                    raise CameraError('focus-position-uncertain')
                config['expected']=target
                return
        raise CameraError('focus-timeout')

    def preflight_camera(self, body, config):
        # Reject unsupported exposure, stale ownership or unavailable storage
        # before even the first offset. The camera checks again on each frame.
        data = self.camera.snapshot()
        if not data.get('armed') or not data.get('ready') or data.get('camera')!=config['camera']:
            raise CameraError('camera-not-armed')
        if data.get('error') or not data.get('capabilities') or not data['storage']['canStart']:
            raise CameraError(data.get('error') or 'focus-camera-unavailable')
        caps = data['capabilities']
        if caps.get('captureTargetRam') is False or caps.get('exposureBusy'):
            raise CameraError('focus-camera-unavailable')
        settings = dict(body['settings'], quantity=1, frameType='LIGHT', encoding='FITS',
                        target='foco-diurno' if self.mode=='daylight' else 'foco-estelar')
        configuration(settings, caps)
        body['settings'] = settings

    def check_search(self, config):
        self.idle()
        hw = self.hardware(config['focuser'])
        self.verify_position(config, hw)
        native = self.observer
        if (self.camera.arm != dict(owner=self.native_owner,camera=config['camera'])
                or native.owner != self.native_owner or native.state(self.train_name) not in TERMINAL
                or int(native.prop('/KStars/Ekos/Scheduler', 'org.kde.kstars.Ekos.Scheduler', 'status')) != 0
                or config['camera'] not in hw['cameras'] or not any(
                    t['id']==config['train'] and t['camera']==config['camera'] and t['focuser']==config['focuser']
                    for t in native.trains())):
            raise CameraError('focus-ownership-lost')
        native.idle()
        return hw

    def move_day(self, position, config):
        hw = self.check_search(config)
        if position == hw['position']:
            return
        self.state = 'moving'
        token = self.dispatch(config, hw, position)
        self.wait_target(config, position, token)
        if self.cancel.wait(.5) or shutting_down():
            raise CameraError('cancelled')

    def capture_day(self, settings, roi, index):
        if self.cancel.is_set() or shutting_down():
            raise CameraError('cancelled')
        self.state = 'measuring'
        settings = dict(settings)
        accepted = self.camera.command('start', dict(requestId='focus-frame-'+self.job+'-'+str(index),
                                                    camera=settings['camera'], settings=settings))
        self.capture_run = accepted['id']
        deadline = time.monotonic()+float(settings['exposure'])+120
        while True:
            if self.cancel.is_set() or shutting_down():
                raise CameraError('cancelled')
            if time.monotonic() >= self.search_deadline:
                raise CameraError('focus-timeout')
            data = self.camera.snapshot()
            run = data.get('run')
            if data.get('error') or not run or run.get('id') != self.capture_run:
                raise CameraError('capture-ownership-lost')
            if run.get('latestImage') and run.get('state') == 'Complete':
                return self.analysis.analyze(run['latestImage'], roi, stars=self.mode=='stars')
            if run.get('state') in ['Aborted', 'Error']:
                raise CameraError('capture-not-completed')
            if time.monotonic() >= deadline:
                raise CameraError('focus-timeout')
            self.cancel.wait(.25)

    def day_run(self, action, body, config, hw):
        # Both metrics use the same bounded sequence of owned Ekos FITS captures.
        settings, roi = copy.deepcopy(body['settings']), body['roi']
        center, step, radius = hw['position'], config['step'], config['travel']
        first, last = center-radius, center+radius
        def check_time():
            if time.monotonic() >= self.search_deadline:
                raise CameraError('focus-timeout')

        def sample(at):
            check_time()
            self.move_day(at, config)
            self.check_search(config)
            value = dict(self.capture_day(settings, roi, len(self.samples)), position=at)
            self.check_search(config)
            check_time()
            with self.lock:
                self.samples.append(value)
            return value

        if action in ('measure','day-measure'):
            self.result = sample(center)
            return
        if first < config['minimum'] or last > config['maximum']:
            raise CameraError('focus-travel-exceeds-limits')
        config.update(minimum=first, maximum=last)

        def inconclusive(reason):
            self.result = dict(quality='inconclusive', reason=reason)
            check_time()
            self.move_day(center, config)

        def sweep(positions):
            points = []
            for at in positions:
                point = sample(at)
                if point.get('quality') != 'measured':
                    return dict(quality='inconclusive', reason=point.get('reason','invalid-image'))
                if self.mode=='stars' and point.get('stars',0)<3:
                    return dict(quality='inconclusive', reason='few-stars')
                if not comparable(self.samples[0],point):
                    return dict(quality='inconclusive', reason='scene-changed')
                points.append(point)
            return select_best(points)

        coarse = sweep(range(first,last+1,step))
        if coarse['quality'] != 'candidate':
            return inconclusive(coarse['reason'])
        fine = config['fine']
        candidate = sweep([coarse['position']+i*fine for i in range(-2,3)])
        if candidate['quality'] != 'candidate':
            return inconclusive(candidate['reason'])
        check_time()
        self.move_day(candidate['position']-fine, config)
        confirmation = sample(candidate['position'])
        if (confirmation.get('quality')!='measured' or not comparable(self.samples[0], confirmation)
                or abs(confirmation['score']/candidate['score']-1) > config['tolerance']/100):
            return inconclusive('confirmation-failed')
        self.result = dict(confirmation, quality='converged')
