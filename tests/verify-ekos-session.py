"""Native-session contracts using fixtures only. No KStars/INDI process is called."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
import hashlib,sqlite3,sys,tempfile,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraError,require_real_device
from ekos_session import EkosSession,profiles
from operation_gate import OperationGate

def denied(code,call):
    try:call()
    except CameraError as error:assert error.code==code,(error.code,code)
    else:raise AssertionError('Expected '+code)

with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'profiles.sqlite'
    with closing(sqlite3.connect(db)) as c:
        c.executescript('CREATE TABLE profile(id,name,host,autoconnect,remotedrivers,scripts,port DEFAULT 7624); CREATE TABLE driver(label,role,profile);')
        for ident,name,driver,remote,scripts in [(1,'Real','Canon DSLR','',''),(2,'Disguised','CCD Simulator','',''),(3,'Remote','Canon DSLR','remote',''),(4,'Script','Canon DSLR','','/tmp/hook')]:
            c.execute('INSERT INTO profile(id,name,host,autoconnect,remotedrivers,scripts) VALUES(?,?,NULL,1,?,?)',(ident,name,remote,scripts))
            c.execute('INSERT INTO driver VALUES(?,?,?)',(driver,'CCD',ident))
        c.commit()
    before=hashlib.sha256(db.read_bytes()).digest();records=profiles(db)
    assert [p['name'] for p in records if p['eligible']]==['Real']
    assert hashlib.sha256(db.read_bytes()).digest()==before

class Device:
    def __init__(self,value):self.value=value
    def indi(self,*args):return self.value
denied('simulator-not-allowed',lambda:require_real_device(Device(''),'CCD Simulator',[]))
denied('simulator-not-allowed',lambda:require_real_device(Device('indi_simulator_ccd'),'Camera',['Camera.DRIVER_INFO.DRIVER_EXEC']))
denied('simulator-not-allowed',lambda:require_real_device(Device('On'),'Camera',['Camera.SIMULATION.ENABLE']))
assert require_real_device(Device('indi_canon_ccd'),'Camera',['Camera.DRIVER_INFO.DRIVER_EXEC'])=='indi_canon_ccd'

class FakeBus:
    owner=':1.fixture'
    def __init__(self):self.e=0;self.i=0;self.calls=[]
    def bind(self):pass
    def contract(self):pass
    def prop(self,path,interface,name):return str(self.e if name=='ekosStatus' else self.i)
    def manager(self,method,*args):
        self.calls.append((method,args))
        if method=='getProfiles':return 'Real'
        if method=='setProfile':return 'true'
        if method=='start':self.e=2
        if method=='connectDevices':self.i=2
        if method=='stop':self.e=self.i=0
        return ''
    def indi(self,method,*args):return ''

record=dict(name='Real',eligible=True,reason=None,drivers=[],autoconnect=False)
bus=FakeBus();camera=SimpleNamespace(arm=None,run=None);mount=SimpleNamespace(arm=None,issued_owner=None,snapshot=lambda:dict(ready=False))
session=EkosSession(OperationGate(),camera,mount,bus,lambda:[record],lambda:False)
assert session.snapshot()['ekosStatus']==0 and bus.calls==[]
body=dict(requestId='request-start-fixture-0001',profile='Real')
assert session.command('start',body)['accepted']
for _ in range(100):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='connected',session.error
assert [x[0] for x in bus.calls].count('connectDevices')==1
session.command('start',body)
assert [x[0] for x in bus.calls].count('start')==1
denied('request-id-reused',lambda:session.command('stop',body))
session.command('disconnect',dict(requestId='request-disconnect-fixture-01'))
assert session.state=='disconnected'
session.command('connect',dict(requestId='request-reconnect-fixture-001'))
for _ in range(100):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='connected'
session.command('stop',dict(requestId='request-stop-fixture-00001'))
assert session.state=='idle' and bus.e==0
bus.calls.clear();session.port_busy=lambda:True
denied('indi-server-already-running',lambda:session.command('start',dict(body,requestId='request-port-fixture-00001')))
assert not any(x[0] in ['setProfile','start','stop'] for x in bus.calls)
session.port_busy=lambda:False
session.profile_reader=lambda:[dict(record,eligible=False,reason='simulator-not-allowed')]
denied('simulator-not-allowed',lambda:session.command('start',dict(body,requestId='request-sim-fixture-000001')))
session.owned=None
denied('session-not-owned',lambda:session.command('stop',dict(requestId='request-foreign-fixture-001')))
print('PASS: read-only profiles, hidden simulators, native connection, explicit ownership, conflict, idempotency; fixtures only')

class AttachedBus(FakeBus):
    def verify_attached_mount(self):
        self.calls.append(('verify-attached',()))
        if getattr(self,'tracking',False):raise CameraError('mount-tracking-active')
    def manager(self,method,*args):
        if method=='start':self.i=3  # Optional declared camera is absent.
        return super().manager(method,*args)

attached=dict(record,serverMode='existing',attachOnly=True)
bus=AttachedBus();session=EkosSession(OperationGate(),camera,mount,bus,lambda:[attached],lambda:True)
body=dict(requestId='attach-shared-onstep-fixture-01',profile='Real')
session.command('start',body)
for _ in range(100):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='attached',session.error
assert session.snapshot()['attachOnly'] and session.snapshot()['sharedServer']
assert not any(method in ['connectDevices','connect_camera','initialize_camera'] for method,args in bus.calls)
session.command('start',body);assert [c[0] for c in bus.calls].count('start')==1
denied('shared-profile-attach-only',lambda:session.command('connect',dict(requestId='deny-global-connect-shared-01')))
bus=AttachedBus();bus.tracking=True
session=EkosSession(OperationGate(),camera,mount,bus,lambda:[attached],lambda:True)
session.command('start',dict(body,requestId='deny-attach-tracking-fixture-01'))
for _ in range(100):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='error' and session.error=='mount-tracking-active'
assert not any(method in ['connectDevices','connect_camera'] for method,args in bus.calls)
bus=AttachedBus();bus.e=bus.i=2
session=EkosSession(OperationGate(),camera,mount,bus,lambda:[attached],lambda:True)
result=session.command('start',dict(body,requestId='adopt-existing-shared-session-01'))
assert result['attachedExisting'] and session.state=='attached' and session.selected is None
assert not any(method in ['start','setProfile','connectDevices','disconnectDevices','stop'] for method,args in bus.calls)
with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'profiles.sqlite'
    with closing(sqlite3.connect(db)) as c:
        c.executescript('CREATE TABLE profile(id,name,host,autoconnect,remotedrivers,scripts,port); CREATE TABLE driver(label,role,profile);')
        for ident,name,auto in [(1,'OnStep safe',0),(2,'OnStep auto',1),(3,'OnStep accessory',0)]:
            c.execute('INSERT INTO profile VALUES(?,?,?,? ,?,?,?)',(ident,name,'localhost',auto,'','',7624))
            c.execute('INSERT INTO driver VALUES(?,?,?)',('LX200 OnStep','Telescopes',ident))
            c.execute('INSERT INTO driver VALUES(?,?,?)',('GPSD','Auxiliary',ident))
        c.execute('INSERT INTO driver VALUES(?,?,?)',('Unsafe accessory','Auxiliary',3))
        c.commit()
    before=db.read_bytes();items={p['name']:p for p in profiles(db)}
    assert items['OnStep safe']['eligible'] and items['OnStep safe']['attachOnly']
    assert not items['OnStep auto']['eligible'] and not items['OnStep accessory']['eligible']
    assert db.read_bytes()==before
print('PASS shared OnStep attach: no device-connect commands, absent camera, tracking guard, profile roles/autoconnect, no database writes')

import threading
class Combined(AttachedBus):
    def prop(self,path,interface,name):
        if name=='status':return '0'
        return super().prop(path,interface,name)
    def active_camera_record(self,records):return dict(attached,expectedCamera='Camera')
    def connect_camera(self,record):self.calls.append(('only-camera',()))
    def initialize_camera(self,record):self.calls.append(('train',()))
    def indi(self,method,*args):
        return 'On' if method=='getSwitch' else 'Camera.CCD_EXPOSURE.CCD_EXPOSURE_VALUE'
bus=Combined();bus.e=2;bus.i=1
camera=SimpleNamespace(arm=None,live=None,pending=None,run=None,lock=threading.Lock(),bus=bus,ready=lambda name:None)
session=EkosSession(OperationGate(),camera,mount,bus,lambda:[attached],lambda:True)
request=dict(requestId='connect-camera-on-existing-shared',cameraOnly=True)
session.command('connect',request)
for _ in range(120):
    if session.state!='connecting':break
    time.sleep(.01)
assert session.state=='partial' and not session.owned,session.error
session.command('connect',request)
assert [x[0] for x in bus.calls]==['only-camera','train']
camera.arm={'owner':bus.owner}
session.command('start',dict(body,requestId='attach-with-armed-camera'))
assert camera.arm and session.state=='attached' and bus.calls[-1][0]=='verify-attached'
camera.live=True
denied('disable-equipment-first',lambda:session.command('start',dict(body,requestId='attach-during-stream')))
denied('equipment-operation-active',lambda:session.command('connect',dict(request,requestId='connect-during-stream')))
print('PASS: either connection order, no automatic profile change or global commands')
