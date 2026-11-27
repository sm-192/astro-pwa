"""Preview FPS tuning fixtures only. No camera, INDI or real stream."""
from pathlib import Path
import runpy,sys,tempfile,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,CameraError,Bus,capabilities
f=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
vector=dict(permission='rw',elements=[dict(name='LIMITS_PREVIEW_FPS',value='10',min='1',max='120')])
caps=capabilities(dict(f['vectors'],LIMITS=vector));assert caps['previewFpsLimit']==dict(value=10,min=1,max=120)
assert capabilities(f['vectors'])['previewFpsLimit'] is None
assert capabilities(dict(f['vectors'],LIMITS=dict(vector,permission='ro')))['previewFpsLimit'] is None
class Receiver:
    def __init__(self,device):self.active=False;self.error=None;self.sequence=0;self.accessed=time.monotonic()
    def start(self):self.active=True
    def close(self):self.active=False
class VideoBus(f['FakeBus']):
    streaming=False;fps=10;reject=False;encoder='RAW'
    def live_encoder(self,camera,value=None):
        if value is not None:self.writes.append(('encoder',value));self.encoder=value
        return dict(value=self.encoder,state='Ok')
    def preview_fps(self,camera,value=None):
        if value is not None:self.writes.append(('fps',value));self.fps=value
        return dict(value=self.fps,state='Alert' if self.reject else 'Ok')
    def indi(self,method,*args):
        if method=='getSwitch' and args[1]=='CCD_VIDEO_STREAM':return 'On' if self.streaming else 'Off'
        return super().indi(method,*args)
    def capture(self,method,*args):
        if method=='toggleVideo':self.writes.append((method,args));self.streaming=args[0]=='true';return ''
        return super().capture(method,*args)
def denied(code,call):
    try:call()
    except CameraError as e:assert e.code==code,(code,e.code)
    else:raise AssertionError('Expected '+code)
with tempfile.TemporaryDirectory() as folder,patch('camera_control.LiveReceiver',Receiver):
    b=VideoBus();c=CameraController(root=Path(folder),bus=b,definitions=lambda d:dict(caps,liveView=True));n=0
    def command(action):
        global n
        n+=1;return c.command(action,dict(camera=b.camera,requestId='fps-fixture-'+str(n).zfill(16)))
    c.snapshot();command('arm');assert b.writes==[],'Opening/arming must not change video limits'
    command('live-start');assert b.fps==60 and b.streaming
    assert b.writes[:2]==[('fps',60),('toggleVideo',('true',))]
    command('live-stop');assert b.fps==10 and not b.streaming and c.live_preview_restore is None
    command('live-start');b.fps=45;command('live-stop');assert b.fps==45,'Preserve external changes'
    caps['previewFpsLimit']=None;b.writes=[];command('live-start');command('live-stop');assert not any(w[0]=='fps' for w in b.writes)
    caps['previewFpsLimit']=dict(value=90,min=1,max=120);b.fps=90;b.writes=[]
    command('live-start');command('live-stop');assert b.fps==90 and not any(w[0]=='fps' for w in b.writes)
    caps['liveEncoder']='RAW';command('live-start');assert b.encoder=='MJPEG'
    command('live-stop');assert b.encoder=='RAW' and c.live_encoder_restore is None
    command('live-start');b.encoder='RAW';b.writes=[];command('live-stop')
    assert not any(w[0]=='encoder' for w in b.writes),'Do not overwrite external encoder change'
    caps['liveEncoder']=None
    caps['previewFpsLimit']=dict(value=10,min=1,max=120);b.fps=10;b.reject=True
    denied('camera-setting-unconfirmed',lambda:command('live-start'));assert not b.streaming and c.live is None
class Fixed(Bus):
    def __init__(self):self._connected_cameras=['Camera'];self.owner=':1.7';self.calls=[]
    def _run(self,args):
        self.calls.append(args);return '60' if args[2].endswith('.getNumber') else 'Ok' if args[2].endswith('.getPropertyState') else 'true'
b=Fixed();assert b.preview_fps('Camera',60)==dict(value=60,state='Ok')
assert b.calls[0][-4:]==['Camera','LIMITS','LIMITS_PREVIEW_FPS','60.0']
denied('invalid-camera',lambda:b.preview_fps('Mount',60))
for value in [True,0,121,float('nan')]:denied('camera-setting-unconfirmed',lambda:b.preview_fps('Camera',value))
print('PASS: preview-only 60fps ceiling on explicit start, bounded capability, fixed property, restore, external changes and failure cleanup')
