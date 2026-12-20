"""Pi-only fixtures: no driver, camera exposure or physical stream is started."""
from pathlib import Path
import io,sys,tempfile,zipfile,zlib,os,threading,json,urllib.request,urllib.error,runpy,time,socket,base64
from unittest.mock import patch
assert sys.platform.startswith('linux'),'Run on Pi only; no Windows HTTP server'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from capture_files import CaptureFiles,FileError
from camera_live import jpeg_frame,LiveReceiver
from PIL import Image
import readonly_api as api
from camera_control import CameraController,CameraError

fixtures=runpy.run_path(str(Path(__file__).with_name('verify-camera-control.py')))
class VideoBus(fixtures['FakeBus']):
    streaming=False
    def indi(self,method,*args):
        if method=='getSwitch' and args[1]=='CCD_VIDEO_STREAM':return 'On' if self.streaming else 'Off'
        return super().indi(method,*args)
    def capture(self,method,*args):
        if method=='toggleVideo':
            self.writes.append((method,args));self.streaming=args[0]=='true';return ''
        return super().capture(method,*args)
class FakeReceiver:
    def __init__(self,device):self.active=False;self.error=None;self.accessed=time.monotonic();self.sequence=0
    def start(self):self.active=True
    def close(self):self.active=False
with tempfile.TemporaryDirectory() as folder,patch('camera_control.LiveReceiver',FakeReceiver):
    bus=VideoBus();camera=CameraController(root=Path(folder)/'captures',bus=bus,definitions=lambda device:dict(fixtures['caps'],liveView=True))
    def request(number,**extra):return dict(requestId='live-fixture-'+str(number).zfill(16),camera=bus.camera,**extra)
    camera.command('arm',request(1));assert not bus.writes
    camera.command('live-start',request(2));assert bus.streaming and camera.snapshot()['live']['owned']
    try:camera.command('start',request(3,settings=fixtures['settings']))
    except CameraError as error:assert error.code=='live-view-active'
    else:raise AssertionError('Exposure and Live View overlapped')
    assert not (Path(folder)/'captures').exists()
    camera.command('live-stop',request(4));assert not bus.streaming
    assert bus.writes==[('toggleVideo',('true',)),('toggleVideo',('false',))]

for fmt,raw,w,h in [('.stream',bytes([80])*600,30,20),('.stream',bytes([200,40,20])*600,30,20),
                     ('.stream.z',zlib.compress(bytes([80])*600),30,20)]:
    data=jpeg_frame(raw,fmt,w,h)
    with Image.open(io.BytesIO(data)) as image:assert image.size==(30,20) and image.format=='JPEG'
buf=io.BytesIO();Image.new('RGB',(1920,1080),'red').save(buf,'JPEG')
with Image.open(io.BytesIO(jpeg_frame(buf.getvalue(),'.stream_jpg'))) as image:
    assert image.size==(1920,1080) and image.getpixel((20,20))[0]>220
assert jpeg_frame(buf.getvalue(),'.stream_jpg')==buf.getvalue(),'Native JPEG must not be recompressed'
large=jpeg_frame(bytes([80])*1920*1080,'.stream',1920,1080)
with Image.open(io.BytesIO(large)) as image:assert image.size==(1920,1080),'Do not reduce supported native streams'
try:jpeg_frame(buf.getvalue()[:100],'.stream_jpg')
except (ValueError,OSError):pass
else:raise AssertionError('Truncated JPEG accepted')

# Feed an actual XML stream to the receiver through a fake socket, never INDI.
xml=(b'<defNumberVector device="FAKE" name="CCD_STREAM_FRAME"><defNumber name="WIDTH">4</defNumber><defNumber name="HEIGHT">3</defNumber></defNumberVector>'+
     (b'<setBLOBVector device="FAKE" name="CCD1"><oneBLOB name="CCD1" format=".stream" size="12">'+base64.b64encode(bytes([80])*12)+b'</oneBLOB></setBLOBVector>')*10)
class FakeSocket:
    def __init__(self):self.chunks=[xml[:41],xml[41:]];self.sent=[]
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def settimeout(self,value):pass
    def sendall(self,value):self.sent.append(value)
    def shutdown(self,*args):pass
    def recv(self,size):
        if self.chunks:return self.chunks.pop(0)
        time.sleep(.01);raise socket.timeout()
sock=FakeSocket()
with patch('camera_live.socket.create_connection',return_value=sock):
    receiver=LiveReceiver('FAKE');receiver.start()
    for _ in range(100):
        if receiver.latest:break
        time.sleep(.01)
    assert receiver.frame()[0]==10,'Do not throttle the source to 5 FPS'
    assert receiver.status()['sequence']==10 and receiver.status()['fps']>0
    with Image.open(io.BytesIO(receiver.latest[2])) as image:assert image.size==(4,3)
    assert all(b'getProperties' in s or b'enableBLOB' in s for s in sock.sent)
    receiver.close();receiver.thread.join(2)
for raw,fmt,w,h in [(b'fits','.fits',1,1),(b'x'*1200,'.stream',30,20),(b'x','.stream',None,None)]:
    try:jpeg_frame(raw,fmt,w,h)
    except ValueError:pass
    else:raise AssertionError('Unsupported live format accepted')

with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)/'captures';root.mkdir();target=root/'m42_24112026'
    for kind in ['light','dark']:
        (target/kind).mkdir(parents=True)
        (target/kind/(kind+'-m42-24112026-0001.fits')).write_bytes(b'SIMPLE  = T'+bytes(range(100)))
    active=target/'light'/'active';active.mkdir();(active/'partial.fits').write_bytes(b'partial')
    outside=Path(temp)/'private';outside.mkdir();(outside/'secret.txt').write_text('MUST NOT LEAK')
    (root/'escape').symlink_to(outside,target_is_directory=True)
    (root/'alias.fits').symlink_to(outside/'secret.txt')
    store=CaptureFiles(root,lambda:'m42_24112026/light/active')
    assert [e['name'] for e in store.listing()['entries']]==['m42_24112026']
    for path in ['../private','/etc','a/../b','a\\b','.env']:
        try:store.listing(path)
        except FileError:pass
        else:raise AssertionError('Path escape accepted')
    for path in ['escape/secret.txt','alias.fits','m42_24112026/light/active/partial.fits']:
        try:store.open_file(path)
        except FileError:pass
        else:raise AssertionError('Symlink or active file accepted')
    files,skipped=store.manifest(['']);assert len(files)==2 and skipped==1
    data=b''.join(store.archive(files))
    with zipfile.ZipFile(io.BytesIO(data)) as zipped:
        assert len(zipped.namelist())==2 and not any('partial' in name for name in zipped.namelist())
        assert all(zipped.read(name).startswith(b'SIMPLE') for name in zipped.namelist())
    server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    def get(path,headers=None):
        try:
            with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers or {})) as response:return response.status,response.read(),response.headers
        except urllib.error.HTTPError as error:return error.code,error.read(),error.headers
    try:
        with patch.object(api,'FILES',store):
            status,body,headers=get('/pwa/bridge/files?path=');assert status==200 and len(json.loads(body)['entries'])==1
            path='/pwa/bridge/files/download?path=m42_24112026/light/light-m42-24112026-0001.fits'
            status,body,headers=get(path,{'Range':'bytes=5-9'});assert status==206 and body==b'E  = '
            assert get(path,{'Range':'bytes=999999-'})[0]==416
            assert get('/pwa/bridge/files/download?path=escape/secret.txt')[0]==404
            status,body,headers=get('/pwa/bridge/files/archive?path=m42_24112026');assert status==200
            assert zipfile.ZipFile(io.BytesIO(body)).testzip() is None
            assert headers['X-Astroberry-Skipped']=='1'
            assert get('/pwa/bridge/files?path=',{'Origin':'http://foreign.invalid'})[0]==403
        receiver=LiveReceiver('FAKE');receiver.active=True;receiver.latest=(1,10,b'not-current')
        assert receiver.frame() is None,'Must not replay stale frames'
        with patch.object(api.CAMERA,'live',None):assert get('/pwa/bridge/camera/live/frame?after=0')[0]==204
        with patch.object(api.CAMERA,'live',None):
            assert get('/pwa/bridge/camera/live/stream')[0]==409
            assert json.loads(get('/pwa/bridge/camera/live/status')[1])['active'] is False
        receiver=LiveReceiver('FAKE');receiver.active=True
        receiver.latest=(1,int(time.time()*1000),buf.getvalue(),time.monotonic())
        def publish():
            for number in range(2,14):
                time.sleep(.025);receiver.latest=(number,int(time.time()*1000),buf.getvalue(),time.monotonic())
            time.sleep(.05);receiver.active=False
        with patch.object(api.CAMERA,'live',receiver):
            assert get('/pwa/bridge/camera/live/stream?after=1')[0]==400
            assert get('/pwa/bridge/camera/live/stream',{'Sec-Fetch-Site':'cross-site'})[0]==403
            publisher=threading.Thread(target=publish);publisher.start()
            status,body,headers=get('/pwa/bridge/camera/live/stream');publisher.join()
            assert status==200 and headers['Content-Type'].startswith('multipart/x-mixed-replace')
            assert body.count(b'--astroberry-frame')>=8,'Continuous frames must not wait for 300ms polling'
            assert buf.getvalue() in body and b'X-Frame-Sequence: 13' in body
            assert api.LIVE_SLOTS.acquire(False);api.LIVE_SLOTS.release()
    finally:server.shutdown();server.server_close();thread.join()
print('PASS: live JPEG/RAW8/RGB/zlib decode, aspect ratio, unsupported/stale frames rejected; no hardware')
print('PASS: capture-only browsing, traversal/symlink rejection, active-file exclusion, streaming ZIP and ranged download')
