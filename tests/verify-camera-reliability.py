"""Telemetry and saved-frame fixtures; never invokes KStars or equipment."""
from pathlib import Path
import sys,runpy,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,CameraError
f=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
def denied(code,call):
    try:call()
    except CameraError as error:assert error.code==code,(code,error.code)
    else:raise AssertionError('Expected '+code)
with tempfile.TemporaryDirectory() as tmp:
    b=f['FakeBus']();flaky=False;busy=False
    def definitions(camera):
        if flaky:raise CameraError('camera-capabilities-unavailable',503)
        return dict(f['caps'],exposureBusy=busy)
    c=CameraController(root=tmp,bus=b,definitions=definitions);number=0
    def body(**extra):
        global number
        number+=1;return dict(requestId='reliable-fixture-'+str(number).zfill(16),camera=b.camera,**extra)
    c.command('arm',body());c.command('start',body(settings=dict(f['settings'],quantity=3)))
    first=c.snapshot();folder=Path(tmp)/first['run']['directory'];prefix=first['run']['prefix']
    one=folder/(prefix+'-0001_1.cr2');one.write_bytes(b'nonempty-native-fixture')
    two=folder/(prefix+'-0001_2.cr2');two.write_bytes(b'')
    (folder/(prefix+'-0001_1.fits')).write_bytes(b'unexpected-format')
    (folder/(prefix+'-0001_3.cr2')).write_bytes(b'not-yet-completed')
    b.completed=2;flaky=True;before=list(b.writes)
    data=c.snapshot();assert b.writes==before
    assert data['ready'] and data['armed'] and data['error'] is None and data['capabilitiesPending']
    assert data['capabilities'] is None and data['warning']=='camera-capabilities-unavailable'
    assert data['run']['completed']==2 and data['run']['saved']==1 and data['run']['latestImage'].endswith(one.name)
    assert not c.run['finished']
    c.command('pause',body());assert c.snapshot()['run']['state']=='Paused'
    c.command('resume',body());assert c.snapshot()['run']['state']=='Running'
    c.command('abort',body());assert c.snapshot()['run']['state']=='Aborted'
    before=list(b.writes)
    denied('camera-capabilities-unavailable',lambda:c.command('start',body(settings=f['settings'])))
    assert b.writes==before,'Missing options must never start a new exposure'
    flaky=False;b.state='Complete';busy=True
    data=c.snapshot();assert not data['capabilitiesPending'] and not c.run['finished']
    two.write_bytes(b'second-confirmed');(folder/(prefix+'-0002.cr2')).write_bytes(b'duplicate-native-number')
    busy=False;data=c.snapshot()
    assert data['run']['saved']==2 and data['run']['savedFileCount']==3
    assert data['run']['savedBytes']==len(one.read_bytes())+len(two.read_bytes())+len(b'duplicate-native-number')
    assert c.run['finished']
    # Current ownership is still mandatory; do not show old progress as current.
    b.camera='Other Camera';data=c.snapshot()
    assert data['error']=='capture-ownership-lost' and data['run'] is None and not data['ready']
print('PASS: partial option discovery retains verified progress; no stale options/repeated exposure; own pause/abort; distinct nonempty saved frames; driver idle and ownership guards')
