"""Explicit OnStep focus and native Ekos HFR/autofocus. GET never moves/captures."""
import copy
import json
import math
import os
from pathlib import Path
import re
import threading
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

from camera_control import CameraError, finite
from power.client import shutting_down
from focus_watchdog import FocusLease
from focus_daylight import select_best

IFACE = 'org.kde.kstars.Ekos.Focus'
PATH = '/KStars/Ekos/Focus'
TERMINAL = {0, 1, 2, 3}


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise CameraError('invalid-focus-settings', 400)
    return value


class NativeFocus:
    """Private non-activating connection; only explicitly allowlisted calls."""
    def __init__(self, signals=False):
        import dbus
        from dbus.mainloop.glib import DBusGMainLoop
        self.bus = dbus.SessionBus(private=True, mainloop=DBusGMainLoop() if signals else None)
        self.owner = str(self.bus.get_name_owner('org.kde.kstars'))
        self.proxy = self.bus.get_object(self.owner, PATH, introspect=False)
        self.receivers = []
        self.contract = ET.fromstring(self.proxy.Introspect(
            dbus_interface='org.freedesktop.DBus.Introspectable', timeout=2))
        for name, signature in [('camera', 's'), ('focuser', 's'), ('status', 's'),
                                ('start', 's'), ('abort', 's'), ('capture', 'sd'),
                                ('canAutoFocus', 's'), ('setAutoFocusParameters', 'siiid')]:
            found = any(m.get('name') == name and ''.join(a.get('type', '') for a in m.findall('arg')
                        if a.get('direction', 'in') == 'in') == signature
                        for i in self.contract.findall('interface') if i.get('name') == IFACE
                        for m in i.findall('method'))
            if not found:
                self.close()
                raise CameraError('focus-contract-unavailable')

    def call(self, method, *args):
        if method not in {'camera', 'focuser', 'status', 'start', 'abort', 'capture',
                          'canAutoFocus', 'setAutoFocusParameters', 'setAutoStarEnabled',
                          'setAutoSubFrameEnabled'}:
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

    def idle(self, preview=None):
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

    def listen(self, callback):
        # Unique sender + object path; unrelated trains and old jobs are filtered below.
        for signal in ['newHFR', 'newStatus']:
            self.receivers.append(self.bus.add_signal_receiver(
                lambda *args, signal=signal: callback(signal, *args), signal_name=signal,
                dbus_interface=IFACE, bus_name=self.owner, path=PATH))

    def pump(self):
        from gi.repository import GLib
        context = GLib.MainContext.default()
        for _ in range(100):
            if not context.pending():
                break
            context.iteration(False)

    def close(self):
        for receiver in self.receivers:
            receiver.remove()
        self.bus.close()


class FocusController:
    def __init__(self, gate, camera, channel, native=NativeFocus, settings=None, lease=FocusLease, analysis=None):
        self.gate, self.camera, self.channel, self.native = gate, camera, channel, native
        self.lease = lease
        self.analysis = analysis
        self.capture_run = None
        self.mode = 'stars'
        self.native_owner = self.train_name = None
        self.path = Path(settings or Path.home()/'astro-pwa/run/focus-settings.json')
        self.marker = self.path.with_name('focus-active.flag')
        self.lock = threading.RLock()
        self.cancel = threading.Event()
        self.active = False
        self.state, self.error, self.result = 'idle', None, None
        self.samples, self.requests = [], {}
        self.job = None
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
        keys = {'train', 'focuser', 'camera', 'minimum', 'maximum', 'step', 'travel', 'tolerance'}
        if not isinstance(body, dict) or set(body) != keys:
            raise CameraError('invalid-focus-settings', 400)
        value = dict(body)
        for k in ['train', 'focuser', 'camera']:
            if not isinstance(value[k], str) or not value[k] or len(value[k]) > 128 or any(ord(c) < 32 for c in value[k]):
                raise CameraError('invalid-focus-settings', 400)
        for k in ['minimum', 'maximum']:
            integer(value[k], 0, 10000000)
        integer(value['step'], 1, 10000)
        integer(value['travel'], 2, 100000)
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
        try:
            at = finite(position['values']['FOCUS_ABSOLUTE_POSITION'], 0, 10000000)
            maximum = finite(group('FOCUS_MAX')['values']['FOCUS_MAX_VALUE'], 1, 10000000)
        except (KeyError, ValueError, TypeError):
            raise CameraError('focus-device-unavailable') from None
        if 'ABORT' not in group('FOCUS_ABORT_MOTION')['values'] or position['state'] not in ['Idle', 'Ok', 'Busy']:
            raise CameraError('focus-device-unavailable')
        moving = position['state'] == 'Busy' or group('REL_FOCUS_POSITION')['state'] == 'Busy'
        conflict = any(v['state'] == 'Busy' for (n, p), v in vectors.items()
                       if p in ['CCD_EXPOSURE', 'ABS_ROTATOR_ANGLE', 'EQUATORIAL_EOD_COORD'])
        conflict |= any(group(p)['values'].get(k) == 'On' for p, k in [
            ('TELESCOPE_MOTION_NS', 'MOTION_NORTH'), ('TELESCOPE_MOTION_NS', 'MOTION_SOUTH'),
            ('TELESCOPE_MOTION_WE', 'MOTION_WEST'), ('TELESCOPE_MOTION_WE', 'MOTION_EAST')])
        cameras = [n for (n, p), v in vectors.items() if p == 'CCD_EXPOSURE'
                   and vectors.get((n, 'CONNECTION'), {}).get('values', {}).get('CONNECT') == 'On'
                   and 'simulator' not in n.lower()
                   and 'simulator' not in vectors.get((n, 'DRIVER_INFO'), {}).get('values', {}).get('DRIVER_EXEC', '').lower()]
        return dict(focuser=name, position=at, maximum=maximum, moving=moving,
                    conflict=bool(conflict), cameras=cameras)

    def snapshot(self):
        # Never initialize a train, connect a device, take an image, or reuse cached readiness.
        native = None
        try:
            hardware = self.hardware()
            native = self.native()
            trains = native.trains()
            error = None
        except Exception as e:
            hardware, trains = None, []
            error = e.code if isinstance(e, CameraError) else 'focus-unavailable'
        finally:
            if native:
                native.close()
        with self.lock:
            return dict(schemaVersion=1, source='ekos-focus', simulated=False,
                        state=self.state, active=self.active,
                        error=self.error or (None if self.result and self.mode == 'daylight' and not self.active else error),
                        connectionError=error,
                        hardware=hardware, trains=trains, settings=copy.deepcopy(self.config),
                        samples=copy.deepcopy(self.samples), result=copy.deepcopy(self.result), job=self.job, mode=self.mode)

    def send(self, name, group, values, kind='Switch'):
        xml = '<new'+kind+'Vector device='+quoteattr(name)+' name='+quoteattr(group)+'>'
        xml += ''.join('<one'+kind+' name='+quoteattr(k)+'>'+str(v)+'</one'+kind+'>' for k, v in values.items())
        self.channel.send(xml+'</new'+kind+'Vector>')

    def mark_active(self):
        self.marker.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.marker, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as file:
            file.write('active\n')
            file.flush()
            os.fsync(file.fileno())

    def command(self, action, body):
        if not isinstance(body, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{16,80}', str(body.get('requestId', ''))):
            raise CameraError('invalid-request', 400)
        if action not in ['configure', 'jog', 'nudge', 'measure', 'start', 'stop', 'day-analyze', 'day-measure', 'day-start']:
            raise CameraError('action-denied', 404)
        expected = {'requestId'} | ({'settings'} if action == 'configure' else {'direction', 'steps'} if action in ['jog','nudge'] else {'path', 'roi'} if action == 'day-analyze' else {'settings', 'roi'} if action.startswith('day-') else set())
        if set(body) != expected:
            raise CameraError('invalid-request', 400)
        with self.lock:
            key = body['requestId']
            if key in self.requests:
                if self.requests[key] != body:
                    raise CameraError('request-id-reused', 400)
                return dict(accepted=True, job=key)
            if action == 'stop':
                self.cancel.set()
                if self.active:
                    # The owning worker verifies the stop and clears its marker.
                    name=self.config['focuser'] if self.config else self.hardware()['focuser']
                    self.send(name, 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                else:
                    # Stop is also available for a manually initiated native focus movement.
                    hw = self.hardware()
                    if self.native_owner and self.train_name:
                        native = self.native()
                        try:
                            if native.owner == self.native_owner:
                                native.call('abort', self.train_name)
                        finally:
                            native.close()
                    self.send(hw['focuser'], 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                    deadline = time.monotonic()+3
                    while self.hardware(hw['focuser'])['moving']:
                        if time.monotonic() > deadline:
                            raise CameraError('focus-stop-unconfirmed')
                        time.sleep(.1)
                    native = self.native()
                    try:
                        stream=self.idle(True)
                        preview=stream[1][1] if stream else None
                        if stream and stream[1][0]!=native.owner:raise CameraError('focus-preview-unavailable')
                        if not self.config and not native.trains():
                            native.manual_idle(hw['focuser'],preview)
                        elif preview:native.idle(preview)
                        else:native.idle()
                    finally:
                        native.close()
                    self.marker.unlink(missing_ok=True)
                    self.error = None
                return dict(accepted=True, job=self.job)
            if action == 'day-analyze':
                if self.active or not self.analysis:
                    raise CameraError('focus-operation-active')
                # Read-only pixels; no train, camera connection or motor calibration needed.
                result = self.analysis.analyze(body['path'], body['roi'])
                self.result = result
                self.mode = 'daylight'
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
            if action == 'configure':
                value = self.validate(body['settings'])
                hw = self.hardware(value['focuser'])
                if hw['moving'] or hw['conflict']:
                    raise CameraError('equipment-operation-active')
                if value['maximum'] > hw['maximum']:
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
            if action=='nudge':
                if config:raise CameraError('invalid-focus-settings',400)
                integer(body['steps'],1,10)
                hw=self.hardware()
                native=self.native()
                try:
                    trains=native.trains()
                    if len(trains)>1:
                        from ekos_session import SessionBus,profiles
                        bus=SessionBus();bus.bind()
                        if bus.owner!=native.owner:raise CameraError('focus-ownership-lost')
                        primary=bus.active_camera_record(profiles())['trainId']
                        trains=[t for t in trains if t['id']==primary]
                        if not trains:raise CameraError('focus-train-unavailable')
                finally:native.close()
                if len(trains)>1 or trains and trains[0]['focuser']!=hw['focuser']:raise CameraError('focus-train-unavailable')
                t=trains[0] if trains else dict(id=None,focuser=hw['focuser'],camera=None)
                # Controller limits only; not a saved or inferred lens calibration.
                config=dict(train=t['id'],focuser=t['focuser'],camera=t['camera'],minimum=0,
                            maximum=hw['maximum'],step=1,travel=2,tolerance=5)
            if not config:
                raise CameraError('focus-calibration-required')
            if action in ['jog','nudge']:
                if body['direction'] not in ['in', 'out']:
                    raise CameraError('invalid-focus-direction', 400)
                integer(body['steps'], 1, 10000)
            if action in ['day-measure', 'day-start']:
                if not self.analysis or not isinstance(body['settings'], dict) or type(body['roi']) not in [int, float] or body['roi'] not in [.25, .5, .8]:
                    raise CameraError('invalid-focus-settings', 400)
                try:
                    finite(body['settings']['exposure'], .00001, 10)
                except (KeyError, TypeError, ValueError):
                    raise CameraError('invalid-focus-settings', 400) from None
            self.cancel.clear()
            self.active, self.state, self.error, self.result = True, 'preparing', None, None
            self.samples, self.job = [], key
            self.capture_run = None
            self.mode = 'daylight' if action.startswith('day-') else 'stars'
            self.requests[key] = copy.deepcopy(body)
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
            manual=action in ('jog','nudge')
            stream=self.idle(manual)
            preview=stream[1][1] if stream else None
            hw = self.hardware(name)
            if hw['moving'] or hw['conflict']:
                raise CameraError('equipment-operation-active')
            if config['maximum'] > hw['maximum'] or not config['minimum'] <= hw['position'] <= config['maximum']:
                raise CameraError('focus-limit-exceeded')
            native = self.native(signals=True)
            if stream and (native.owner!=stream[1][0] or preview not in hw['cameras']):
                raise CameraError('focus-preview-unavailable')
            if action=='nudge' and config['train'] is None:
                if preview:native.manual_idle(name,preview)
                else:native.manual_idle(name)
                self.native_owner,self.train_name=native.owner,None
            else:
                if preview:native.idle(preview)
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
            if action in ['day-measure', 'day-start']:
                if config['camera'] not in hw['cameras'] or body['settings'].get('camera') != config['camera']:
                    raise CameraError('focus-camera-unavailable')
                lease = self.lease(name, 1805)
                self.mark_active()
                issued = True
                self.day_run(action, body, config, hw)
                issued = False
                self.state = 'complete'
                return
            if action in ['jog','nudge']:
                hw=self.hardware(name)
                if hw['moving'] or hw['conflict'] or not config['minimum']<=hw['position']<=config['maximum']:
                    raise CameraError('equipment-operation-active')
                target = hw['position'] + body['steps'] * (1 if body['direction'] == 'out' else -1)
                if not config['minimum'] <= target <= min(config['maximum'], hw['maximum']):
                    raise CameraError('focus-limit-exceeded')
                # Acquire the camera lock before starting the short watchdog.
                # Never spend its deadline waiting for a telemetry poll.
                with self.camera.lock:
                    if self._idle_locked(True)!=stream:
                        raise CameraError('focus-preview-unavailable')
                    self.mark_active()
                    lease = self.lease(name, 2 if action=='nudge' else 32)
                    if self.cancel.is_set() or shutting_down():
                        raise CameraError('cancelled')
                    if stream:self.camera.focus_preview=stream
                    self.state = 'moving'
                    issued = True  # An uncertain write must still be followed by STOP.
                    self.send(name, 'ABS_FOCUS_POSITION', dict(FOCUS_ABSOLUTE_POSITION=target), 'Number')
                deadline = time.monotonic()+(2 if action=='nudge' else 30)
                while True:
                    if self.cancel.wait(.15) or shutting_down():
                        raise CameraError('cancelled')
                    at = self.hardware(name)
                    if at['conflict'] or stream and (self.camera.live is not stream[0] or not stream[0].active or
                            self.camera.live_owner!=stream[1] or stream[0].error or stream[0].frame_age()>=5000):
                        raise CameraError('equipment-operation-active')
                    if not at['moving'] and at['position']==target:
                        self.state = 'complete'
                        break
                    if time.monotonic() > deadline:
                        raise CameraError('focus-timeout')
                issued = False
                return
            if train['camera'] != config['camera'] or config['camera'] not in hw['cameras'] or str(native.call('camera', train['name'])) != config['camera'] or str(native.call('focuser', train['name'])) != name:
                raise CameraError('focus-camera-unavailable')
            events = {'terminal': None, 'busy': False}
            def event(signal, *args):
                if not args or str(args[-1]) != train['name']:
                    return
                if signal == 'newHFR':
                    hfr, position, autofocus, _ = args
                    if bool(autofocus) != (action == 'start'):
                        return
                    try:
                        hfr = finite(float(hfr), .01, 10000)
                        position = finite(float(position), config['minimum'], config['maximum'])
                    except (TypeError, ValueError):
                        return
                    with self.lock:
                        self.samples.append(dict(hfr=hfr, position=position))
                        self.samples = self.samples[-100:]
                else:
                    value = int(args[0][0])
                    if value not in TERMINAL:
                        events['busy'] = True
                    else:
                        events['terminal'] = value
            native.listen(event)
            if action == 'start':
                if hw['position']-config['travel'] < config['minimum'] or hw['position']+config['travel'] > config['maximum']:
                    raise CameraError('focus-travel-exceeds-limits')
                if not native.call('canAutoFocus', train['name']):
                    raise CameraError('autofocus-unavailable')
                if not native.call('setAutoFocusParameters', train['name'], 64, config['step'], config['travel'], config['tolerance']):
                    raise CameraError('focus-settings-unconfirmed')
                if not native.call('setAutoStarEnabled', True, train['name']) or not native.call('setAutoSubFrameEnabled', False, train['name']):
                    raise CameraError('focus-settings-unconfirmed')
            self.state = 'autofocus' if action == 'start' else 'measuring'
            lease = self.lease(name, 605 if action == 'start' else 125, native.owner, train['name'])
            self.mark_active()
            issued = True
            accepted = native.call('start', train['name']) if action == 'start' else native.call('capture', train['name'], 0.0)
            if not accepted:
                raise CameraError('focus-command-rejected')
            deadline = time.monotonic()+(600 if action == 'start' else 120)
            while True:
                if self.cancel.wait(.15) or shutting_down():
                    raise CameraError('cancelled')
                native.pump()
                at = self.hardware(name)
                if not config['minimum'] <= at['position'] <= config['maximum']:
                    raise CameraError('focus-limit-exceeded')
                current = native.state(train['name'])
                if current not in TERMINAL:
                    events['busy'] = True
                if events['terminal'] in [2, 3]:
                    raise CameraError('autofocus-failed')
                settled = current in TERMINAL and not at['moving'] and not at['conflict']
                if action == 'measure' and self.samples and settled:
                    self.result = dict(quality='measured', hfr=self.samples[-1]['hfr'], position=at['position'])
                    break
                if action == 'start' and events['terminal'] == 1 and settled:
                    positions = {s['position'] for s in self.samples}
                    if len(positions) < 3 or not self.samples:
                        raise CameraError('focus-insufficient-samples')
                    # Native completion is necessary; a small isolated HFR is never called focused.
                    self.result = dict(quality='converged', hfr=self.samples[-1]['hfr'], position=at['position'])
                    break
                if time.monotonic() > deadline:
                    raise CameraError('focus-timeout')
            issued = False
            self.state = 'complete'
        except Exception as error:
            self.error = error.code if isinstance(error, CameraError) else 'focus-response-uncertain'
            self.state = 'cancelled' if self.error == 'cancelled' else 'error'
        finally:
            if action in ['day-measure', 'day-start'] and self.capture_run:
                try:
                    run = self.camera.run
                    if run and run.get('id') == self.capture_run and not run.get('finished'):
                        self.camera.command('abort', dict(requestId='focus-abort-'+body['requestId'], camera=config['camera']))
                except Exception:
                    self.error, self.state = 'focus-stop-unconfirmed', 'error'
            if issued:
                try:
                    if native and action in ['start', 'measure']:
                        native.call('abort', train['name'])
                except Exception:
                    pass
                try:
                    self.send(name, 'FOCUS_ABORT_MOTION', dict(ABORT='On'))
                    deadline = time.monotonic()+3
                    while True:
                        hw = self.hardware(name)
                        terminal = not native or action not in ['start', 'measure'] or native.state(train['name']) in TERMINAL
                        if not hw['moving'] and not hw['conflict'] and terminal:
                            break
                        if time.monotonic() > deadline:
                            raise CameraError('focus-stop-unconfirmed')
                        time.sleep(.1)
                except Exception:
                    self.error, self.state = 'focus-stop-unconfirmed', 'error'
            if action in ('jog','nudge'):
                self.camera.focus_preview=None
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

    def move_day(self, position, config):
        if not config['minimum'] <= position <= config['maximum']:
            raise CameraError('focus-limit-exceeded')
        if self.cancel.is_set() or shutting_down():
            raise CameraError('cancelled')
        self.state = 'moving'
        self.send(config['focuser'], 'ABS_FOCUS_POSITION', dict(FOCUS_ABSOLUTE_POSITION=position), 'Number')
        deadline = time.monotonic()+30
        while True:
            if self.cancel.wait(.1) or shutting_down():
                raise CameraError('cancelled')
            hw = self.hardware(config['focuser'])
            if not hw['moving'] and abs(hw['position']-position) <= 1:
                if self.cancel.wait(.5):
                    raise CameraError('cancelled')
                return
            if time.monotonic() >= deadline:
                raise CameraError('focus-timeout')

    def capture_day(self, settings, roi, index):
        if self.cancel.is_set() or shutting_down():
            raise CameraError('cancelled')
        self.state = 'measuring'
        settings = dict(settings, quantity=1, frameType='LIGHT', encoding='FITS', target='foco-diurno')
        accepted = self.camera.command('start', dict(requestId='focus-frame-'+self.job+'-'+str(index),
                                                    camera=settings['camera'], settings=settings))
        self.capture_run = accepted['id']
        deadline = time.monotonic()+float(settings['exposure'])+120
        while True:
            if self.cancel.is_set() or shutting_down():
                raise CameraError('cancelled')
            data = self.camera.snapshot()
            run = data.get('run')
            if data.get('error') or not run or run.get('id') != self.capture_run:
                raise CameraError('capture-ownership-lost')
            if run.get('latestImage') and run.get('state') == 'Complete':
                return self.analysis.analyze(run['latestImage'], roi)
            if run.get('state') in ['Aborted', 'Error']:
                raise CameraError('capture-not-completed')
            if time.monotonic() >= deadline:
                raise CameraError('focus-timeout')
            self.cancel.wait(.25)

    def day_run(self, action, body, config, hw):
        settings, roi = body['settings'], body['roi']
        if action == 'day-measure':
            value = self.capture_day(settings, roi, 0)
            self.samples = [dict(value, position=hw['position'])]
            self.result = dict(value, position=hw['position'])
            return
        center, step = int(hw['position']), config['step']
        radius = min(config['travel'], 4*step)
        positions = sorted({round(center-radius+i*radius/4) for i in range(9)})
        if len(positions) < 5 or positions[0] < config['minimum'] or positions[-1] > config['maximum']:
            raise CameraError('focus-travel-exceeds-limits')
        started = time.monotonic()
        def sample(at):
            if time.monotonic()-started > 1800:
                raise CameraError('focus-timeout')
            self.move_day(at, config)
            result = self.capture_day(settings, roi, len(self.samples))
            value = dict(result, position=at)
            with self.lock:
                self.samples.append(value)
            return value
        coarse = []
        for at in positions:
            point = sample(at)
            coarse.append(point)
            if point.get('quality') != 'measured':
                self.result = dict(quality='inconclusive', reason=point.get('reason', 'no-texture'))
                self.move_day(center, config)
                return
        candidate = select_best(coarse)
        if candidate['quality'] != 'candidate':
            self.result = candidate
            self.move_day(center, config)
            return  # Never guess an infinity stop or extend travel automatically.
        fine_step = max(1, step//4)
        fine_positions = [candidate['position']+i*fine_step for i in range(-2, 3)]
        if step >= 4 and all(positions[0] <= at <= positions[-1] for at in fine_positions):
            fine = [sample(at) for at in fine_positions]
            refined = select_best(fine)
            if refined['quality'] == 'candidate':
                candidate = refined
        # Approach the selected point in the same direction as the sweep.
        before = max(config['minimum'], candidate['position']-step)
        self.move_day(before, config)
        confirmation = sample(candidate['position'])
        if confirmation.get('score') is None or abs(confirmation['score']/candidate['score']-1) > .15:
            self.result = dict(quality='inconclusive', reason='confirmation-failed')
            self.move_day(center, config)
            return
        self.result = dict(confirmation, quality='converged', metric='smoothed-gradient-energy')
