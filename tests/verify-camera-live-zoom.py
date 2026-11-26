"""Electronic zoom contract fixtures only: no INDI, camera or focus commands."""
from pathlib import Path
import runpy,sys,tempfile,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,CameraError,capabilities,Bus
f=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
v=dict(f['vectors'],eoszoom=dict(permission='rw',elements=[dict(name='eoszoom',value='0')]))
assert capabilities(v)['liveZoom']==[1,5,10]
assert capabilities(f['vectors'])['liveZoom']==[]
assert capabilities(dict(v,eoszoom=dict(permission='ro',elements=[dict(name='eoszoom')])) )['liveZoom']==[]
def denied(code,call):
    try:call()
    except CameraError as e:assert e.code==code,(e.code,code)
    else:raise AssertionError('Expected '+code)
class Receiver:
    def __init__(self,device):self.active=False;self.accessed=time.monotonic();self.sequence=0;self.error=None
    def start(self):self.active=True
    def close(self):self.active=False
class VideoBus(f['FakeBus']):
    streaming=False;zoom=1;zoom_error=False
    def indi(self,method,*args):
        if method=='getSwitch' and args[1]=='CCD_VIDEO_STREAM':return 'On' if self.streaming else 'Off'
        return super().indi(method,*args)
    def capture(self,method,*args):
        if method=='toggleVideo':self.writes.append((method,args));self.streaming=args[0]=='true';return ''
        return super().capture(method,*args)
    def live_zoom(self,camera,value=None):
        if value is not None:self.writes.append(('zoom',value));self.zoom=value
        return dict(value=str(self.zoom),state='Alert' if self.zoom_error else 'Ok')
with tempfile.TemporaryDirectory() as folder,patch('camera_control.LiveReceiver',Receiver):
    b=VideoBus();caps=dict(f['caps'],liveView=True,liveZoom=[1,5,10]);c=CameraController(root=Path(folder),bus=b,definitions=lambda d:caps)
    n=0
    def command(action,**extra):
        global n
        n+=1;return c.command(action,dict(requestId='live-zoom-fixture-'+str(n).zfill(16),camera=b.camera,**extra))
    denied('camera-not-armed',lambda:command('live-zoom',zoom=5))
    command('arm');denied('live-not-owned',lambda:command('live-zoom',zoom=5));command('live-start')
    for value in [True,0,2,100,'5']:denied('invalid-live-zoom',lambda:command('live-zoom',zoom=value))
    for value in [5,10,1]:command('live-zoom',zoom=value);assert c.snapshot()['live']['zoom']==value
    b.state='Running';denied('capture-active',lambda:command('live-zoom',zoom=5));b.state='Idle'
    caps['liveZoom']=[];denied('live-zoom-unsupported',lambda:command('live-zoom',zoom=5));caps['liveZoom']=[1,5,10]
    command('live-zoom',zoom=10);command('live-stop');assert b.zoom==1 and not b.streaming and c.live is None
    command('live-start');b.zoom_error=True
    denied('live-zoom-unconfirmed',lambda:command('live-zoom',zoom=5))
    denied('live-zoom-unconfirmed',lambda:command('live-stop'))
    assert not b.streaming and c.live is None,'Failed zoom reset must still stop the stream'
    command('release')
class FixedBus(Bus):
    def __init__(self):self.owner=':1.23';self._connected_cameras=['Camera'];self.calls=[]
    def _run(self,args):
        self.calls.append(args)
        return '5' if args[2].endswith('.getText') else 'Ok' if args[2].endswith('.getPropertyState') else 'true'
b=FixedBus();assert b.live_zoom('Camera',5)==dict(value='5',state='Ok')
assert b.calls[0][-4:]==['Camera','eoszoom','eoszoom','5']
denied('invalid-camera',lambda:b.live_zoom('Mount',5))
denied('invalid-live-zoom',lambda:b.live_zoom('Camera','5'))
print('PASS: native electronic zoom capability, arm/owner/queue guards, fixed property, reset and stop despite reset failure')
