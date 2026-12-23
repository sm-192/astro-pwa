"""Focus contract fixtures. No real D-Bus/INDI/camera/motor access."""
import copy
from pathlib import Path
import sys
import tempfile
import threading
import time
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraError
from focus_control import FocusController,NativeFocus
from operation_gate import OperationGate

with patch('gps_kstars.NativeObserver') as observer,patch('ekos_session.SessionBus') as session,patch('ekos_session.profiles',return_value=[]):
    n=object.__new__(NativeFocus)
    b=session.return_value
    o=observer.return_value
    n.owner=b.owner=o.owner=':1.test'
    o.idle.side_effect=lambda **opts:bool(opts.get('manual_camera_train'))
    b.prop.side_effect=lambda path,iface,name:'1' if name=='indiStatus' else '0'
    b.active_camera_record.return_value={'trainId':'8','attachOnly':True}
    n.trains=lambda:[{'id':'8','name':'Main','camera':'Camera','focuser':'LX200 OnStep'}]
    b.indi.return_value='On';b._run.return_value='0'
    n.idle()
    b.indi.return_value='Off'
    try:n.idle();raise AssertionError('missing camera')
    except CameraError as e:assert e.code=='focus-camera-unavailable'


class Camera:
    lock = threading.Lock()
    pending = live = run = None


class Native:
    owner = ':1.99'
    mode = 'success'
    commands = []
    def __init__(self, signals=False):
        self.callback = None
        self.count = 0
        self.started = False
    def trains(self):
        return [dict(id='8', name='Focus fixture', camera='Camera', focuser='OnStep')]
    def idle(self,preview=None):
        assert preview in (None,'Camera')
    def state(self, train):
        return 5 if self.started and self.count < 4 else 1 if self.started else 0
    def prop(self, *args):
        return 0
    def call(self, method, *args):
        self.commands.append(method)
        if method == 'camera':
            return 'Camera'
        if method == 'focuser':
            return 'OnStep'
        if method in ['start', 'capture']:
            self.started = True
        if method == 'abort':
            self.started = False
        return True
    def listen(self, callback):
        self.callback = callback
    def pump(self):
        self.count += 1
        if self.mode == 'hang':
            return
        self.callback('newStatus', (5,), 'Focus fixture')
        pos = 500 if self.mode == 'one-position' else 480+self.count*10
        self.callback('newHFR', 2+abs(self.count-2), pos, 'start' in self.commands, 'Focus fixture')
        self.callback('newHFR', float('nan'), pos, True, 'Focus fixture')
        self.callback('newHFR', .1, pos, True, 'Different train')
        if self.count >= 4:
            self.callback('newStatus', (1,), 'Focus fixture')
    def close(self):
        pass


class Lease:
    completed = 0
    durations = []
    def __init__(self, *args):
        self.durations.append(args[1])
    def complete(self):
        Lease.completed += 1
    def abandon(self):
        pass


hw = dict(focuser='OnStep', position=500, minimum=0, maximum=10000, session=42, micronsPerStep=2, token=0, acknowledgement='Idle', moving=False,
          conflict=False, cameras=['Camera'])
settings = dict(train='8', focuser='OnStep', camera='Camera', minimum=100, maximum=1000,
                step=10, travel=40, fine=2, tolerance=5, micronsPerStep=2)


def wait(controller):
    deadline = time.monotonic()+5
    while controller.active and time.monotonic() < deadline:
        time.sleep(.02)
    assert not controller.active


with tempfile.TemporaryDirectory() as temporary, patch('operation_gate.shutting_down', return_value=False), patch('focus_control.shutting_down', return_value=False):
    gate = OperationGate()
    c = FocusController(gate, Camera(), None, native=Native, lease=Lease,
                        analysis=object(), settings=Path(temporary)/'focus.json')
    commands = []
    c.hardware = lambda name=None: dict(hw,stamp=time.monotonic()*1000)
    def send(name, group, values, kind='Switch'):
        commands.append((group, values))
        if group == 'ASTROBERRY_FOCUS_MOVE':
            assert values['FROM']==hw['position']
            hw.update(position=values['TARGET'],token=values['TOKEN'],acknowledgement='Ok')
    c.send = send
    def request(action, **body):
        if action not in ('stop','renew','release'):
            body['session']=42
        if action in ('start','measure'):
            body.update(settings=dict(camera='Camera',exposure=1),roi=.5)
        return c.command(action, dict(requestId='fixture-request-'+str(time.monotonic_ns()), **body))
    assert c.snapshot()['settings'] is None and not commands and not Native.commands
    # Handshake, release racing startup, watchdog and both ends of travel.
    job=request('hold',direction='in')['job']
    request('release',job=job)
    wait(c)
    assert not commands
    job=request('hold',direction='out')['job']
    wait(c)
    assert not commands
    for sign in ('out','in'):
        hw.update(position=9690 if sign=='out' else 310)
        commands.clear()
        job=request('hold',direction=sign)['job']
        request('release',job='previous-job')
        request('renew',job=job,sequence=1)
        try:
            request('renew',job=job,sequence=1)
            raise AssertionError('stale heartbeat')
        except CameraError:pass
        time.sleep(.21)
        request('renew',job=job,sequence=2)
        wait(c)
        assert [x[1]['TARGET'] for x in commands]==([9840,9990,10000] if sign=='out' else [160,10,0]),commands
        assert c.state=='complete'
    for release in (True,False):
        hw.update(position=1000)
        commands.clear()
        job=request('hold',direction='out')['job']
        request('renew',job=job,sequence=1)
        time.sleep(.08)
        if release:request('release',job=job)
        wait(c)
        assert commands[0][0]=='ASTROBERRY_FOCUS_MOVE' and commands[-1][0]=='FOCUS_ABORT_MOTION'
        assert c.error is None and not c.marker.exists()
        try:request('renew',job=job,sequence=2);raise AssertionError('expired gesture')
        except CameraError:pass
    commands.clear()
    hw.update(position=9,canCenter=True,centerState='Idle')
    for changed in [dict(confirmCenter=False), dict(position=10)]:
        try:
            request('recenter',**dict(dict(position=9,confirmCenter=True),**changed))
            raise AssertionError('invalid confirmation accepted')
        except CameraError as e:
            assert e.code=='focus-center-confirmation'
    assert not commands
    def center(name,group,values,kind='Switch'):
        assert group=='Foc1Rate' and values==dict(Focus1_0='Off',Focus1_2='On')
        commands.append(group)
        hw.update(position=5000,centerState='Ok')
    with patch.object(c,'send',side_effect=center):
        request('recenter',position=9,confirmCenter=True)
        wait(c)
        assert c.state=='complete' and c.result['quality']=='recentered', c.error
        assert c.reference==5000 and commands==['Foc1Rate']
    commands.clear()
    hw.update(position=500)
    try:
        request('start')
        raise AssertionError('uncalibrated focus accepted')
    except CameraError as error:
        assert error.code == 'focus-calibration-required'
    request('nudge', direction='out', steps=2)
    wait(c)
    assert c.config is None and hw['position']==502 and Lease.durations[-1]==32
    assert not c.path.exists(), 'uncalibrated nudge persisted invented calibration'
    from types import SimpleNamespace
    live=SimpleNamespace(device='Camera',active=True,error=None,frame_age=lambda:10)
    Camera.live=live;Camera.arm=dict(owner=Native.owner,camera='Camera')
    Camera.live_owner=(Native.owner,'Camera')
    # Manual input only: both limits, away from a limit, hold crossing the
    # threshold, release before acknowledgement and incorrect readback.
    with patch.dict(hw,autoCenter=True,relative=-91):
        origin_changed=threading.Event()
        def auto_send(name,group,values,kind='Switch'):
            if group=='Foc1Rate':
                center(name,group,values,kind)
                origin_changed.set()
            else:
                send(name,group,values,kind)
        with patch.object(c,'send',side_effect=auto_send):
            for position,direction,target in [(9,'in',4999),(0,'in',4999),(10000,'out',5001),(9,'out',10),(9700,'out',9701)]:
                hw['position']=position
                commands.clear()
                request('nudge',direction=direction,steps=1)
                wait(c)
                assert c.state=='complete' and hw['position']==target,(c.error,commands)
                assert commands.count('Foc1Rate')==int(target in (4999,5001))
                assert c.reference==5091
            for release in (True,False):
                commands.clear()
                hw['position']=310
                origin_changed.clear()
                job=request('hold',direction='in')['job']
                request('renew',job=job,sequence=1)
                assert origin_changed.wait(.5)
                if not release:
                    for i in range(2,10):
                        time.sleep(.05)
                        request('renew',job=job,sequence=i)
                        if hw['position']==4850:break
                request('release',job=job)
                wait(c)
                targets=[v[1]['TARGET'] for v in commands if v[0]=='ASTROBERRY_FOCUS_MOVE']
                assert targets==([160] if release else [160,4850]),commands
                assert c.reference==5091 and c.error is None and commands.count('Foc1Rate')==1
            commands.clear()
            hw['position']=0
            def wrong(*args):
                center(*args)
                hw['position']=4900
            with patch.object(c,'send',side_effect=wrong):
                request('nudge',direction='in',steps=1)
                wait(c)
                assert c.error=='focus-center-unconfirmed' and commands==['Foc1Rate']
    commands.clear()
    request('nudge',direction='in',steps=1)
    wait(c)
    assert c.state=='complete' and hw['position']==501 and Camera.live is live
    request('nudge',direction='out',steps=1)
    wait(c)
    assert c.state=='complete' and hw['position']==502 and Camera.live is live
    count=len(commands)
    for key,value in [('pending',True),('run',dict(finished=False)),('arm',None),('live_owner',(':1.other','Camera'))]:
        with patch.object(Camera,key,value):
            request('nudge',direction='out',steps=1)
            wait(c)
            assert c.state=='error' and len(commands)==count
    with patch.object(live,'frame_age',return_value=5001):
        request('nudge',direction='out',steps=1)
        wait(c)
        assert c.error=='focus-preview-unavailable' and len(commands)==count
    Camera.live=None
    with patch.object(Native,'trains',return_value=[]),patch.object(Native,'manual_idle',create=True) as check:
        request('nudge',direction='in',steps=1)
        wait(c)
        check.assert_called_once_with('OnStep')
        assert hw['position']==501 and c.state=='complete' and Lease.durations[-1]==32
        check.side_effect=CameraError('equipment-operation-active')
        count=len(commands)
        request('nudge',direction='out',steps=1)
        wait(c)
        assert len(commands)==count and c.error=='equipment-operation-active'
        check.side_effect=None
        hw['position']=0
        request('nudge',direction='in',steps=1)
        wait(c)
        assert len(commands)==count and c.error=='focus-limit-exceeded'
    try:
        request('nudge', direction='out', steps=301)
        raise AssertionError('oversized uncalibrated step accepted')
    except CameraError:
        pass
    hw['position']=500;commands.clear();Native.commands.clear()
    request('configure', settings=settings)
    assert not commands and not Native.commands
    assert FocusController(gate, Camera(), None, settings=c.path).config == settings
    try:
        request('nudge',direction='out',steps=1)
        raise AssertionError('manual nudge bypassed configured limits')
    except CameraError as error:
        assert error.code=='invalid-focus-settings'
    for change in [dict(minimum=-1), dict(step=True), dict(travel=5000), dict(tolerance=float('nan'))]:
        try:
            request('configure', settings=dict(settings, **change))
            raise AssertionError(change)
        except CameraError:
            pass
    request('jog', direction='out', steps=10)
    wait(c)
    assert c.state == 'complete' and hw['position'] == 510
    Camera.live=live
    request('jog',direction='in',steps=10)
    wait(c)
    assert c.state=='complete' and hw['position']==500 and c.camera.focus_preview is None
    # A custom limit must shorten a held move even with live video running.
    hw.update(position=995)
    job=request('hold',direction='out')['job']
    request('renew',job=job,sequence=1)
    wait(c)
    assert hw['position']==1000 and c.state=='complete' and c.camera.focus_preview is None
    assert Camera.live is live
    Camera.live=None
    assert not any(n in Native.commands for n in ['start', 'capture'])
    hw['position']=995
    request('jog', direction='out', steps=10)
    wait(c)
    assert c.error == 'focus-limit-exceeded'
    hw['position']=500
    with patch.object(c,'send',side_effect=lambda *a:None):
        request('jog',direction='in',steps=1)
        time.sleep(.25)
        assert c.active and gate.owner
        try:
            gate.check('camera')
            raise AssertionError('camera allowed during focus')
        except CameraError:
            pass
        request('stop')
        wait(c)
        assert c.state=='cancelled' and gate.owner is None
    Camera.live = object()
    request('start')
    wait(c)
    assert c.error == 'camera-operation-active' and 'start' not in Native.commands
    Camera.live = None
    hw['position'] = 110
    with patch.object(c,'preflight_camera'):
        request('start')
        wait(c)
    assert c.error == 'focus-travel-exceeds-limits',c.error
    with patch('focus_control.shutting_down', return_value=True):
        hw['position'] = 500
        request('jog', direction='in', steps=10)
        wait(c)
        assert c.state == 'cancelled'
    c.marker.write_text('active\n')
    recovered = FocusController(gate, Camera(), None, native=Native, lease=Lease, settings=c.path)
    recovered.hardware, recovered.send = c.hardware, c.send
    assert recovered.error == 'focus-stop-unconfirmed'
    gate.inhibit = lambda: recovered.error == 'focus-stop-unconfirmed'
    try:
        gate.check('camera')
        raise AssertionError('capture allowed after interrupted focus')
    except CameraError:
        pass
    with gate.hold('mount-link-connect'):
        gate.check('mount-link')
    try:
        with gate.hold('mount-link-jog'):
            raise AssertionError('movement allowed before STOP recovery')
    except CameraError:
        pass
    recovered.command('stop', dict(requestId='recover-focus-stop-fixture'))
    assert recovered.error is None and not recovered.marker.exists()
    gate.check('camera')
print('PASS: foco sem hardware; calibracao, limites, HFR, curva, falha, cancelamento e exclusao')
