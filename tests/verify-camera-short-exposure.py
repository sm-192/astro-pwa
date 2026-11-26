"""Subsecond and Force BULB regressions; no hardware or native D-Bus used."""
from pathlib import Path
import runpy,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import Bus,CameraController,CameraError,capabilities,configuration

def denied(code,call):
    try:call()
    except CameraError as e:assert e.code==code,(e.code,code)
    else:raise AssertionError('Expected '+code)

f=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
vectors=f['vectors']
vectors['CCD_FORCE_BLOB']=dict(permission='rw',elements=[dict(name='On',value='On'),dict(name='Off',value='Off')])
vectors['CCD_EXPOSURE_PRESETS']=dict(elements=[dict(name='p0',label='bulb'),dict(name='p1',label='0.5'),dict(name='p2',label='1/4'),dict(name='p3',label='0/0'),dict(name='p4',label='1;cmd')])
caps=capabilities(vectors)
assert caps['forceBulb'] is True and caps['subsecondPresets']==[dict(label='0.5',seconds=.5),dict(label='1/4',seconds=.25)]
configuration(f['settings'],caps)
denied('subsecond-preset-required',lambda:configuration(dict(f['settings'],exposure=.333),caps))
assert configuration(dict(f['settings'],exposure=60),caps)['exposure']==60

class Transport(Bus):
    def __init__(self):self.owner=':1.fixture';self._connected_cameras=['Camera'];self.calls=[]
    def _run(self,args):self.calls.append(args);return 'true'
b=Transport();b.disable_force_bulb('Camera')
assert [a[2:] for a in b.calls]==[
 ['org.kde.kstars.INDI.setSwitch','Camera','CCD_FORCE_BLOB','Off','On'],
 ['org.kde.kstars.INDI.sendProperty','Camera','CCD_FORCE_BLOB']]
denied('invalid-camera',lambda:b.disable_force_bulb('Other'))

class Fake(f['FakeBus']):
    def disable_force_bulb(self,name):
        assert name==self.camera
        self.writes.append(('disable-force-bulb',()))
        vectors['CCD_FORCE_BLOB']['elements'][0]['value']='Off'
        vectors['CCD_FORCE_BLOB']['elements'][1]['value']='On'
    def enable_force_bulb(self,name):
        assert name==self.camera
        self.writes.append(('restore-force-bulb',()))
        vectors['CCD_FORCE_BLOB']['elements'][0]['value']='On'
        vectors['CCD_FORCE_BLOB']['elements'][1]['value']='Off'
    def reconnect_camera(self,name):
        assert name==self.camera
        self.writes.append(('reconnect-only-camera',()))
    def capture(self,method,*args):
        if method=='clearSequenceQueue':self.count=0;self.state='Invalid';return ''
        return super().capture(method,*args)
with tempfile.TemporaryDirectory() as tmp:
    bus=Fake();c=CameraController(root=tmp,bus=bus,definitions=lambda name:capabilities(vectors))
    c.command('arm',dict(requestId='short-arm-fixture-00001',camera=bus.camera))
    c.command('start',dict(requestId='short-start-fixture-0001',camera=bus.camera,settings=f['settings']))
    assert [call[0] for call in bus.writes]==['disable-force-bulb','loadSequenceQueue','start']
    c.snapshot();bus.state='Complete'
    c.command('start',dict(requestId='long-after-short-000001',camera=bus.camera,settings=dict(f['settings'],exposure=60)))
    assert [call[0] for call in bus.writes][-5:]==['restore-force-bulb','reconnect-only-camera','restore-force-bulb','loadSequenceQueue','start']
    assert capabilities(vectors)['forceBulb'] is True and c.force_bulb_restore is None
    c.snapshot();bus.state='Complete'
    c.command('start',dict(requestId='short-before-clear-00001',camera=bus.camera,settings=f['settings']))
    c.snapshot();bus.state='Complete'
    c.command('clear',dict(requestId='short-clear-restore-00001',camera=bus.camera))
    assert capabilities(vectors)['forceBulb'] is True and c.force_bulb_restore is None and c.run is None
print('PASS: advertised subsecond presets, unknown times rejected, exact OneOfMany writes, Force BULB disabled before short exposure, long exposures allowed; fixtures only')
