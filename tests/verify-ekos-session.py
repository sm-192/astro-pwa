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
