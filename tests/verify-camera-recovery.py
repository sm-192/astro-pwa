"""Persistent reference, explicit queue recovery and disk guards. Fixtures only."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import runpy,sys,tempfile,json,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,CameraError
from camera_state import SessionJournal,valid
f=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
class Bus(f['FakeBus']):
    train_ok=True;bus_id='1'*32
    def session_identity(self):return self.bus_id
    def verify_recovery_train(self,camera,train):return self.train_ok and camera==self.camera and train=='Primary'
    def capture(self,method,*args):
        if method=='clearSequenceQueue':self.writes.append((method,args));self.count=0;self.state='Invalid';return ''
        return super().capture(method,*args)
number=0
def request(bus,**extra):
    global number
    number+=1;return dict(requestId='recovery-fixture-'+str(number).zfill(16),camera=bus.camera,**extra)
def denied(code,call):
    try:call()
    except CameraError as e:assert e.code==code,(code,e.code)
    else:raise AssertionError('Expected '+code)
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'captures';bus=Bus()
    def controller():return CameraController(root=root,bus=bus,definitions=lambda d:f['caps'])
    one=controller();one.snapshot();assert not root.exists() and not bus.writes
    one.command('arm',request(bus));one.command('start',request(bus,settings=f['settings']));one.snapshot()
    data=one.journal.path.read_bytes();mtime=one.journal.path.stat().st_mtime_ns;record=json.loads(data)
    assert valid(record) and record['stage']=='started'
    two=controller();before=list(bus.writes);snapshot=two.snapshot()
    assert two.run is None and two.arm is None and snapshot['recovery']['canRecover']
    assert bus.writes==before and two.journal.path.stat().st_mtime_ns==mtime,'Opening must not write/adopt/control'
    session=record['run']['id']
    denied('recovery-unavailable',lambda:two.command('recover',request(bus,sessionId='old-page')))
    with patch('camera_state.boot_id',return_value='00000000-0000-0000-0000-000000000000'):
        rebooted=controller();assert not rebooted.snapshot()['recovery']['canRecover']
        denied('recovery-unavailable',lambda:rebooted.command('recover',request(bus,sessionId=session)))
    old_owner=bus.owner;bus.owner=':1.777';denied('recovery-unavailable',lambda:two.command('recover',request(bus,sessionId=session)));bus.owner=old_owner
    bus.bus_id='2'*32;denied('recovery-unavailable',lambda:two.command('recover',request(bus,sessionId=session)));bus.bus_id='1'*32
    bus.train_ok=False;denied('capture-train-unavailable',lambda:two.command('recover',request(bus,sessionId=session)));bus.train_ok=True
    original=bus.job.findtext('Exposure');bus.job.find('Exposure').text='9'
    denied('recovery-queue-mismatch',lambda:two.command('recover',request(bus,sessionId=session)));assert two.run is None
    bus.job.find('Exposure').text=original
    old_placeholder=bus.job.findtext('PlaceholderFormat');bus.job.find('PlaceholderFormat').text='/light-m42-24112026-another-session-%s4'
    denied('recovery-queue-mismatch',lambda:two.command('recover',request(bus,sessionId=session)))
    bus.job.find('PlaceholderFormat').text=old_placeholder
    body=request(bus,sessionId=session);two.command('recover',body);two.command('recover',body)
    assert bus.writes==before and two.run is not None and two.arm is None
    denied('camera-not-armed',lambda:two.command('abort',request(bus)))
    two.command('arm',request(bus));assert bus.writes==before
    two.command('abort',request(bus));two.snapshot();two.command('clear',request(bus))
    three=controller();assert three.journal.record['stage']=='cleared' and not three.snapshot()['recovery']['canRecover']
    denied('recovery-unavailable',lambda:three.command('recover',request(bus,sessionId=session)))
    # Corruption, traversal and symlinks never become an adopted queue.
    altered=copy.deepcopy(record);altered['run']['relative']='../private';assert not valid(altered)
    three.journal.path.write_text(json.dumps(altered));assert SessionJournal(root).error
    outside=Path(tmp)/'private.json';outside.write_bytes(data);three.journal.path.unlink();three.journal.path.symlink_to(outside)
    assert SessionJournal(root).error and outside.read_bytes()==data
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'captures';bus=Bus();c=CameraController(root=root,bus=bus,definitions=lambda d:f['caps']);c.command('arm',request(bus))
    with patch('camera_control.shutil.disk_usage',return_value=SimpleNamespace(free=1024)):
        assert c.snapshot()['storage']['canStart'] is False
        denied('capture-storage-low',lambda:c.command('start',request(bus,settings=f['settings'])))
    assert not root.exists() and not bus.writes,'Low disk must block before file/hardware changes'
    with patch('camera_state.os.replace',side_effect=OSError('fixture no space')):
        denied('session-recording-failed',lambda:c.command('start',request(bus,settings=f['settings'])))
    assert not bus.writes,'Cannot record prepared session: no queue load/start'
    c.command('start',request(bus,settings=f['settings']));c.snapshot()
    with patch('camera_control.shutil.disk_usage',return_value=SimpleNamespace(free=0)):
        c.command('pause',request(bus));c.snapshot();before=list(bus.writes)
        denied('capture-storage-low',lambda:c.command('resume',request(bus)));assert bus.writes==before
        c.command('abort',request(bus))
with tempfile.TemporaryDirectory() as tmp:
    bus=Bus();c=CameraController(root=tmp,bus=bus,definitions=lambda d:f['caps']);c.command('arm',request(bus))
    save=c.journal.save
    def fail_after_start(run,stage,restore,bus_id=None):
        if stage=='started':raise OSError('fixture interrupted after dispatch')
        return save(run,stage,restore,bus_id)
    command=request(bus,settings=f['settings'])
    with patch.object(c.journal,'save',side_effect=fail_after_start):
        denied('session-recording-failed',lambda:c.command('start',command))
        denied('session-recording-failed',lambda:c.command('start',command))
    assert [call[0] for call in bus.writes].count('start')==1
    after=CameraController(root=tmp,bus=bus,definitions=lambda d:f['caps'])
    assert after.journal.record['stage']=='prepared' and not after.snapshot()['recovery']['canRecover']
short=runpy.run_path(str(Path(__file__).with_name('verify-camera-short-exposure.py')))
class PresetBus(short['Fake']):
    def session_identity(self):return '3'*32
    def verify_recovery_train(self,camera,train):return camera==self.camera and train=='Primary'
with tempfile.TemporaryDirectory() as tmp:
    bus=PresetBus();definitions=lambda d:short['capabilities'](short['vectors'])
    one=CameraController(root=tmp,bus=bus,definitions=definitions)
    one.command('arm',request(bus));one.command('start',request(bus,settings=short['f']['settings']))
    assert one.journal.record['restoreBulb'] and definitions(None)['forceBulb'] is False
    two=CameraController(root=tmp,bus=bus,definitions=definitions)
    two.command('recover',request(bus,sessionId=one.run['id']));two.command('arm',request(bus))
    bus.state='Complete';two.snapshot();two.command('clear',request(bus))
    assert definitions(None)['forceBulb'] is True and not two.journal.record['restoreBulb']
print('PASS: no automatic recovery, same boot/owner/train/fingerprint fences, explicit rearm, historical reboot, corrupt references, low disk and atomic-save failure before exposure')
