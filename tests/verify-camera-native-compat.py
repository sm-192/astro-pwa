"""Regressions from the first physical test. All commands below use fixtures."""
from pathlib import Path
from types import SimpleNamespace
import runpy,sys,time,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,CameraError,capabilities
from ekos_session import EkosSession
from operation_gate import OperationGate

def denied(code,call):
    try:call()
    except CameraError as error:assert error.code==code,(error.code,code)
    else:raise AssertionError('Expected '+code)

fixture=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
vectors=fixture['vectors'];vectors['CCD_CAPTURE_TARGET']=dict(elements=[dict(name='RAM',value='On')])
assert capabilities(vectors)['captureTargetRam'] is True
vectors['CCD_CAPTURE_TARGET']['elements'][0]['value']='Off'
assert capabilities(vectors)['captureTargetRam'] is False

controller=CameraController()
controller.run=dict(relative='own',prefix='light-target-26112026',observed_completed=2)
assert controller.completed_image('own/light-target-26112026-0001_1.cr2')
assert controller.completed_image('own/light-target-26112026-0002.fits')
assert controller.completed_image('own/light-target-26112026-0001_2.cr2')
assert not controller.completed_image('own/light-target-26112026-0001_3.cr2')
controller.run['observed_completed']=1
assert not controller.completed_image('own/light-target-26112026-0001_2.cr2')
assert not controller.completed_image('foreign/light-target-26112026-0001_1.cr2')
assert not controller.completed_image('own/light-target-26112026-0001_other.cr2')
controller.run['settings']=dict(encoding='Native',formatLabel='RAW')
assert not controller.completed_image('own/light-target-26112026-0001_1.fits')
assert controller.completed_image('own/light-target-26112026-0001_1.cr2')
controller.run['settings']=dict(encoding='FITS')
assert not controller.completed_image('own/light-target-26112026-0001_1.cr2')

class ClearBus(fixture['FakeBus']):
    def capture(self,method,*args):
        if method=='clearSequenceQueue':self.count=0;self.state='Invalid';return ''
        return super().capture(method,*args)

with tempfile.TemporaryDirectory() as tmp:
    bus=ClearBus();caps=dict(fixture['caps'],exposureBusy=False,captureTargetRam=True)
    own=CameraController(root=tmp,bus=bus,definitions=lambda name:caps)
    body=lambda ident,**extra:dict(requestId=ident,camera=bus.camera,**extra)
    denied('capture-not-owned',lambda:own.command('clear',body('clear-foreign-fixture-001')))
    own.command('arm',body('clear-arm-fixture-000001'))
    caps['captureTargetRam']=False
    denied('camera-ram-required',lambda:own.command('start',body('clear-card-fixture-00001',settings=fixture['settings'])))
    assert not bus.writes
    caps['captureTargetRam']=True
    own.command('start',body('clear-start-fixture-00001',settings=fixture['settings']));own.snapshot()
    denied('capture-active',lambda:own.command('clear',body('clear-active-fixture-0001')))
    bus.state='Complete';bus.completed=3
    caps['exposureBusy']=True
    denied('camera-exposure-active',lambda:own.command('clear',body('clear-driver-busy-000001')))
    caps['exposureBusy']=False
    marker=Path(tmp)/'preserved.raw';marker.write_bytes(b'preserved')
    own.command('clear',body('clear-done-fixture-000001'))
    assert marker.read_bytes()==b'preserved' and own.run is None and own.arm is None and bus.count==0

class SharedBus:
    owner=':1.fixture'
    def __init__(self):self.e=0;self.i=0;self.calls=[]
    def bind(self):pass
    def contract(self):pass
    def prop(self,path,interface,name):return str(self.e if name=='ekosStatus' else self.i)
    def manager(self,method,*args):
        self.calls.append(method)
        if method=='getProfiles':return 'Camera only'
        if method=='setProfile':return 'true'
        if method=='start':self.e=2
        assert method not in ['connectDevices','disconnectDevices','stop'],'Shared server got a global command'
        return ''
    def connect_camera(self,record):self.calls.append('connect-one-camera');self.i=2
    def initialize_camera(self,record):self.calls.append('initialize-camera-train')

bus=SharedBus();camera=SimpleNamespace(arm=None);mount=SimpleNamespace(arm=None,issued_owner=None)
record=dict(name='Camera only',eligible=True,reason=None,autoconnect=False,serverMode='existing',executables=['indi_canon_ccd'])
session=EkosSession(OperationGate(),camera,mount,bus,lambda:[record],lambda:True)
session.command('start',dict(requestId='camera-shared-start-00001',profile=record['name']))
for _ in range(100):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='connected',session.error
assert bus.calls.count('connect-one-camera')==1
assert bus.calls.count('initialize-camera-train')==1
denied('shared-server-stop-not-supported',lambda:session.command('stop',dict(requestId='camera-shared-stop-000001')))
assert session.snapshot()['sharedServer'] is True
print('PASS: actual native RAW suffix, confirmed-only preview, RAM destination, shared server connects camera individually and never globally stops devices')

from unittest.mock import patch
from camera_control import Bus
native=Bus();native.owner=':1.fixture';native._camera_method=(native.owner,'mainCameraDeviceName');native._connected_cameras=['Camera']
with patch.object(native,'active_capture_trains',return_value=[]),patch.object(native,'_run') as run:
 denied('capture-train-unavailable',lambda:native.capture('camera'))
 run.assert_not_called()
with patch.object(native,'active_capture_trains',return_value=[('active','Camera')]),patch.object(native,'indi',return_value='On'),patch.object(native,'_run',side_effect=['0','Camera']) as run:
 assert native.capture('camera')=='Camera'
 assert run.call_args_list[0].args[0][-2:]==['active','false']
print('PASS: main camera lookup never queries inactive historical optical trains')

class PendingCameraBus(fixture['FakeBus']):
    def prop(self,path,interface,name):
        if name=='indiStatus':return '1'
        return super().prop(path,interface,name)
with tempfile.TemporaryDirectory() as folder:
    b=PendingCameraBus();c=CameraController(root=folder,bus=b,definitions=lambda _:fixture['caps'])
    assert c.ready()[1]==b.camera
    class OffCameraBus(PendingCameraBus):
        def indi(self,method,*args):
            if method=='getSwitch' and args[:2]==(self.camera,'CONNECTION'):return 'Off'
            return super().indi(method,*args)
    off=OffCameraBus();c=CameraController(root=folder,bus=off,definitions=lambda _:fixture['caps'])
    denied('select-ekos-camera',lambda:c.ready())

class PendingSharedBus(SharedBus):
    def connect_camera(self,record):
        self.calls.append('connect-one-camera');self.i=1;self.selected_camera='Camera'
    def indi(self,method,*args):
        return 'On' if method=='getSwitch' else 'Camera.CCD_EXPOSURE.CCD_EXPOSURE_VALUE'
b=PendingSharedBus()
from unittest.mock import Mock
c=SimpleNamespace(arm=None,bus=SimpleNamespace(owner=b.owner),ready=Mock(return_value=(['Camera'],'Camera')))
s=EkosSession(OperationGate(),c,mount,b,lambda:[record],lambda:True)
s.command('start',dict(requestId='camera-pending-shared-0001',profile=record['name']))
for _ in range(100):
    if s.state!='connecting':break
    time.sleep(.01)
assert s.state=='partial' and s.error is None
c.ready.assert_called_once_with('Camera')
assert b.calls.count('connect-one-camera')==1 and b.calls.count('initialize-camera-train')==1
assert not any(x in b.calls for x in ['connectDevices','disconnectDevices','stop'])
s.command('connect',dict(requestId='camera-pending-reconnect-01'))
for _ in range(100):
    if s.state!='connecting':break
    time.sleep(.01)
assert s.state=='partial' and s.error is None and c.ready.call_count==2
print('PASS: camera individually ready with aggregate INDI pending; disconnected camera denied; shared devices never connected')

from mount_control import MountController
from ekos_session import SessionBus
class Stationary(SessionBus):
    owner=':1.99'
    busy=None
    binary='indi_lx200_OnStep'
    def __init__(self):pass
    def bind(self):pass
    def indi(self,method,*args):
        if method=='getDevices':return 'Mount'
        if method=='getProperties':return '\n'.join('Mount.'+x for x in [
            'DRIVER_INFO.DRIVER_EXEC','EQUATORIAL_EOD_COORD.RA','TELESCOPE_PARK.PARK',
            'TELESCOPE_MOTION_NS.MOTION_NORTH','TELESCOPE_MOTION_WE.MOTION_EAST','ABS_FOCUS_POSITION.POSITION'])
        if method=='getText':return self.binary
        if method=='getSwitch':return 'On' if args[1]=='CONNECTION' or args[2]==self.busy else 'Off'
        raise AssertionError(method)
    def _run(self,args):
        assert args[2].endswith('.getPropertyState')
        return 'Busy' if args[-1]==self.busy else 'Idle'

with tempfile.TemporaryDirectory() as folder:
    b=PendingCameraBus();b.extra=True
    c=CameraController(root=folder,bus=b,definitions=lambda _:fixture['caps'])
    m=MountController(camera=c);c.mount_allowed=m.camera_allowed
    stationary=Stationary()
    with patch('ekos_session.SessionBus',return_value=stationary):
        assert c.ready()[1]==b.camera
        for busy in ['EQUATORIAL_EOD_COORD','TELESCOPE_PARK','MOTION_EAST','TRACK_ON','ABS_FOCUS_POSITION']:
            stationary.busy=busy
            denied('camera-only-required',c.ready)
        c.live=SimpleNamespace(active=True)
        c.live_owner=(b.owner,b.camera)
        c.focus_preview=(c.live,c.live_owner)
        assert c.ready()[1]==b.camera
        stationary.busy='MOTION_EAST'
        denied('camera-only-required',c.ready)
        c.live=c.live_owner=c.focus_preview=None
        stationary.busy=None;stationary.owner=':1.10'
        denied('camera-only-required',c.ready)
        stationary.owner=b.owner;stationary.binary='other'
        denied('camera-only-required',c.ready)
        stationary.binary='indi_lx200_OnStep';m.issued_owner=(b.owner,'Mount')
        denied('camera-only-required',c.ready)
    assert not b.writes
print('PASS: camera plus idle OnStep without Mount coordinates, wrong owner/driver/motion rejected')
