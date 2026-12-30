"""Loopback bridge: offline catalog GET and explicit camera-only commands."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs,quote
import json,threading,hmac,os,re,time
from kstars_catalog import lookup
from camera_control import CameraController,CameraError
from capture_files import CaptureFiles,FileError
from image_preview import ImagePreview
from polar_alignment import PolarAlignment,PolarError
from plate_alignment import PlateAlignment
from mount_control import MountController
from operation_gate import OperationGate
from ekos_session import EkosSession
from native_profiles import ProfileEditor
from gps_status import GPS
from gps_kstars import GPSSynchronizer
from power_backend import PowerBridge,authorized_prepare,prepare_operations
from power.client import shutting_down
from mount_link import MountLink
from focus_control import FocusController
from focus_daylight import DaylightAnalysis

SLOTS=threading.BoundedSemaphore(2)
# Slow camera discovery and catalog reads must not starve focus or block
# the status used to stop a gesture. Commands still go through OperationGate.
FOCUS_READ_SLOTS=threading.BoundedSemaphore(2)
FOCUS_MANUAL_SLOT=threading.BoundedSemaphore(1)
LINK_SLOTS=threading.BoundedSemaphore(2)
LIVE_SLOTS=threading.BoundedSemaphore(2)
CAMERA=CameraController()
GATE=OperationGate()
MOUNT=MountController(gate=GATE,camera=CAMERA)
CAMERA.operation_guard=GATE.check
CAMERA.mount_allowed=MOUNT.camera_allowed
CAMERA.equipment_guard=MOUNT.capture_allowed
SESSION=EkosSession(GATE,CAMERA,MOUNT)
MOUNT_LINK=MountLink(GATE,CAMERA,MOUNT,SESSION)
FILES=CaptureFiles(CAMERA.root,lambda: CAMERA.run['relative'] if CAMERA.run and not CAMERA.run.get('finished') else None)
FOCUS=FocusController(GATE,CAMERA,MOUNT_LINK.native.channel,analysis=DaylightAnalysis(FILES,CAMERA.completed_image))
GATE.inhibit=lambda:FOCUS.error=='focus-stop-unconfirmed'
FILE_SLOTS=threading.BoundedSemaphore(2)
PREVIEW=ImagePreview(FILES,CAMERA.completed_image)
POLAR=PolarAlignment(FILES,completed=CAMERA.completed_image,camera=CAMERA,gate=GATE)
POLAR.tracking_reader=lambda:MOUNT.read()['tracking'] if MOUNT.arm else None
ALIGNMENT=PlateAlignment(FILES,completed=CAMERA.completed_image,camera=CAMERA,mount=MOUNT,gate=GATE)


def gps_sync_safe():
    # Armed/connected is permitted; actual operations keep their observer fixed.
    return not (FOCUS.active or CAMERA.pending or CAMERA.live or
                CAMERA.run and not CAMERA.run.get('finished') or
                MOUNT.issued_owner or MOUNT.state in ['slewing','parking'] or
                SESSION.state=='connecting' or POLAR.site or
                POLAR.state=='solving' or ALIGNMENT.state not in ['idle','complete','error'])


GPS_SYNC=GPSSynchronizer(GPS,GATE,gps_sync_safe)
POWER=PowerBridge()
EDITOR=ProfileEditor(GATE,SESSION,lambda:gps_sync_safe() and MOUNT_LINK.state=='idle')


class Handler(BaseHTTPRequestHandler):
    server_version='AstroberryReadOnly/1'
    def log_message(self,*args):pass  # Never log raw user queries.
    def reply(self,status,data):
        body=json.dumps(data,ensure_ascii=True).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)));self.end_headers()
        if self.command!='HEAD':
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError):pass
        self.close_connection=True
    def do_GET(self):
        if len(self.path)>16384:return self.reply(414,{'error':'query-too-long'})
        origin=self.headers.get('Origin')
        try:
            if origin and (urlsplit(origin).scheme not in ['http','https'] or urlsplit(origin).netloc!=self.headers.get('Host')):
                return self.reply(403,{'error':'origin-denied'})
            path=urlsplit(self.path)
            if path.scheme or path.netloc:return self.reply(400,{'error':'invalid-path'})
        except ValueError:return self.reply(400,{'error':'invalid-url'})
        if path.path.startswith('/pwa/bridge/files'):return self.files(path)
        if path.path=='/pwa/bridge/focus':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            if not FOCUS_READ_SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            try:return self.reply(200,dict(FOCUS.snapshot(),csrf=CAMERA.csrf))
            finally:FOCUS_READ_SLOTS.release()
        if path.path=='/pwa/bridge/mount-link':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            if not LINK_SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            try:return self.reply(200,dict(MOUNT_LINK.snapshot(),csrf=CAMERA.csrf))
            finally:LINK_SLOTS.release()
        if path.path in ['/pwa/bridge/power/status','/pwa/bridge/power/battery']:
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            value=POWER.snapshot()
            return self.reply(200,value if path.path.endswith('/status') else dict(battery=value.get('battery'),simulated=value.get('simulated'),connected=value.get('connected'),lastValidAt=value.get('lastValidAt')))
        if path.path in ['/pwa/bridge/gps','/pwa/bridge/gps/observer']:
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            data=GPS.observer_snapshot() if path.path.endswith('/observer') else GPS.snapshot()
            return self.reply(200,dict(data,kstarsSync=GPS_SYNC.snapshot()))
        if path.path in ['/pwa/bridge/camera/live/stream','/pwa/bridge/camera/live/status']:
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            receiver=CAMERA.live
            if path.path.endswith('/status'):
                return self.reply(200,receiver.status() if receiver else dict(active=False,sequence=0,frameTime=None,frameAgeMs=None,fps=0,error=None))
            return self.live_stream(receiver)
        if path.path=='/pwa/bridge/session/profiles':
            if path.query or self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
            try:catalog=EDITOR.store.catalog()
            except Exception:return self.reply(503,{'error':'profiles-unavailable'})
            return self.reply(200,dict(catalog,csrf=CAMERA.csrf))
        if path.path=='/pwa/bridge/session':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if not SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            try:return self.reply(200,dict(SESSION.snapshot(),csrf=CAMERA.csrf))
            finally:SLOTS.release()
        if path.path=='/pwa/bridge/mount':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if not SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            try:return self.reply(200,dict(MOUNT.snapshot(),csrf=CAMERA.csrf))
            finally:SLOTS.release()
        if path.path=='/pwa/bridge/alignment':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            return self.reply(200,dict(ALIGNMENT.snapshot(),csrf=CAMERA.csrf))
        if path.path=='/pwa/bridge/polar':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            return self.reply(200,dict(POLAR.snapshot(),csrf=CAMERA.csrf))
        if path.path=='/pwa/bridge/camera/live/frame':
            try:
                params=parse_qs(path.query,strict_parsing=True,max_num_fields=1)
                if set(params)-{'after'} or len(params.get('after',['0']))!=1:raise ValueError()
                after=int(params.get('after',['0'])[0])
                if not 0<=after<=1000000000:raise ValueError()
            except ValueError:return self.reply(400,{'error':'invalid-query'})
            frame=CAMERA.live.frame(after) if CAMERA.live else None
            self.send_response(200 if frame else 204);self.send_header('Cache-Control','no-store')
            self.send_header('Content-Type','image/jpeg');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(frame[2]) if frame else 0))
            if frame:
                self.send_header('X-Frame-Sequence',str(frame[0]));self.send_header('X-Frame-Time',str(frame[1]))
            self.end_headers()
            if frame and self.command!='HEAD':
                try:self.wfile.write(frame[2])
                except (BrokenPipeError,ConnectionResetError):pass
            self.close_connection=True;return
        if path.path=='/pwa/bridge/health':return self.reply(200,{'schemaVersion':1,'readOnly':False,'realOnly':True,'commandsEnabled':['camera','mount','session'],'mountCommandsEnabled':True})
        if path.path=='/pwa/bridge/camera':
            if path.query:return self.reply(400,{'error':'invalid-query'})
            if not SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            try:return self.reply(200,CAMERA.snapshot())
            finally:SLOTS.release()
        if path.path!='/pwa/bridge/catalog':return self.reply(404,{'error':'not-found'})
        try:
            params=parse_qs(path.query,strict_parsing=True,max_num_fields=1)
            if set(params)!= {'q'} or len(params['q'])!=1:raise ValueError()
            query=params['q'][0]
        except ValueError:return self.reply(400,{'error':'invalid-query'})
        if not SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
        try:
            obj=lookup(query)
            return self.reply(200,{'schemaVersion':1,'source':'KStars','frame':'J2000','readOnly':True,'commandsEnabled':False,'object':obj})
        except ConnectionError:return self.reply(503,{'error':'kstars-unavailable'})
        except (ValueError,OverflowError):return self.reply(400,{'error':'invalid-query-or-metadata'})
        except Exception:return self.reply(502,{'error':'catalog-unavailable'})
        finally:SLOTS.release()
    def do_HEAD(self):self.do_GET()
    def live_stream(self,receiver):
        # GET never enables the camera. Only a previously started own receiver.
        if not receiver or not receiver.active:return self.reply(409,{'error':'live-not-owned'})
        if not LIVE_SLOTS.acquire(blocking=False):return self.reply(429,{'error':'live-viewers-busy'})
        try:
            self.connection.settimeout(3)
            self.send_response(200)
            self.send_header('Content-Type','multipart/x-mixed-replace; boundary=astroberry-frame')
            self.send_header('Cache-Control','no-store, no-cache, must-revalidate')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Accel-Buffering','no')
            self.end_headers()
            if self.command=='HEAD':return
            sequence=0;started=time.monotonic()
            while receiver.active and CAMERA.live is receiver:
                frame=receiver.frame(sequence)
                if not frame:
                    latest=receiver.latest
                    age=receiver.frame_age(latest)
                    if (latest and (age is None or age>5000)) or (not latest and time.monotonic()-started>5):break
                    time.sleep(.01);continue
                sequence,stamp,data=frame
                header=('--astroberry-frame\r\nContent-Type: image/jpeg\r\nContent-Length: '+str(len(data))+
                        '\r\nX-Frame-Sequence: '+str(sequence)+'\r\nX-Frame-Time: '+str(stamp)+'\r\n\r\n').encode('ascii')
                self.wfile.write(header);self.wfile.write(data);self.wfile.write(b'\r\n');self.wfile.flush()
                # No per-viewer queue: after a slow write, take only latest.
        except (OSError,TimeoutError):pass
        finally:
            self.close_connection=True
            LIVE_SLOTS.release()
    def files(self,path):
        if self.headers.get('Sec-Fetch-Site')=='cross-site':return self.reply(403,{'error':'origin-denied'})
        if not FILE_SLOTS.acquire(blocking=False):return self.reply(429,{'error':'downloads-busy'})
        sent=False
        try:
            params=parse_qs(path.query,keep_blank_values=True,strict_parsing=True,max_num_fields=128)
            if path.path in ['/pwa/bridge/files/preview','/pwa/bridge/files/image-info']:
                if set(params)-{'path','stretch'} or len(params.get('path',[]))!=1 or len(params.get('stretch',['auto']))!=1:raise FileError('invalid-query')
                result=PREVIEW.render(params['path'][0],params.get('stretch',['auto'])[0])
                if path.path.endswith('image-info'):return self.reply(200,result['meta'])
                self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Cache-Control','no-store')
                self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(result['jpeg'])))
                self.end_headers();sent=True
                if self.command!='HEAD':self.wfile.write(result['jpeg'])
                self.close_connection=True;return
            if path.path=='/pwa/bridge/files':
                if set(params)-{'path'} or len(params.get('path',['']))!=1:raise FileError('invalid-query')
                return self.reply(200,FILES.listing(params.get('path',[''])[0]))
            if path.path=='/pwa/bridge/files/download':
                if set(params)!={'path'} or len(params['path'])!=1:raise FileError('invalid-query')
                with FILES.open_file(params['path'][0]) as source:
                    size=os.fstat(source.fileno()).st_size;start,end=0,size-1
                    partial=self.headers.get('Range')
                    if partial:
                        match=re.fullmatch(r'bytes=(\d*)-(\d*)',partial)
                        if not match or not any(match.groups()) or not size:raise FileError('invalid-range',416)
                        start=int(match[1]) if match[1] else max(0,size-int(match[2]))
                        end=min(size-1,int(match[2])) if match[1] and match[2] else size-1
                        if start>=size or end<start:raise FileError('invalid-range',416)
                    self.send_response(206 if partial else 200)
                    self.send_header('Content-Type','application/octet-stream')
                    self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(params['path'][0].rsplit('/',1)[-1],safe=''))
                    self.send_header('Content-Length',str(max(0,end-start+1)));self.send_header('Accept-Ranges','bytes')
                    if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                    self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();sent=True
                    if self.command!='HEAD':
                        source.seek(start);remaining=end-start+1
                        while remaining>0:
                            data=source.read(min(256*1024,remaining))
                            if not data:break
                            self.wfile.write(data);remaining-=len(data)
                self.close_connection=True;return
            if path.path=='/pwa/bridge/files/archive':
                if set(params)!={'path'}:raise FileError('invalid-selection')
                files,skipped=FILES.manifest(params['path'])
                self.send_response(200);self.send_header('Content-Type','application/zip')
                self.send_header('Content-Disposition','attachment; filename="astroberry-capturas.zip"')
                self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('X-Astroberry-Skipped',str(skipped));self.end_headers();sent=True
                if self.command!='HEAD':
                    for data in FILES.archive(files):self.wfile.write(data)
                self.close_connection=True;return
            raise FileError('not-found',404)
        except (FileError,ValueError) as error:
            if not sent:self.reply(getattr(error,'status',400),{'error':getattr(error,'code','invalid-query')})
            else:self.close_connection=True
        except (OSError,TimeoutError):
            if not sent:self.reply(503,{'error':'files-unavailable'})
            else:self.close_connection=True
        finally:FILE_SLOTS.release()
    def do_POST(self):
        # No cross-origin writes, HTML form submissions, or generic method routing.
        try:
            path=urlsplit(self.path)
            if path.scheme or path.netloc or path.query:raise ValueError()
            if path.path=='/pwa/bridge/power/prepare':
                if self.client_address[0] not in ['127.0.0.1','::1'] or not authorized_prepare(self.headers.get('X-Astro-Power-Token','')):
                    return self.reply(403,{'error':'prepare-denied'})
                if self.headers.get('Content-Length')!='2' or self.headers.get('Transfer-Encoding'):
                    return self.reply(400,{'error':'invalid-request'})
                self.connection.settimeout(3)
                if self.rfile.read(2)!=b'{}':return self.reply(400,{'error':'invalid-request'})
                MOUNT_LINK.cancel.set();MOUNT_LINK.tests_enabled=False;MOUNT_LINK.rotator_enabled=False;MOUNT_LINK.control_epoch+=1
                FOCUS.cancel.set()
                return self.reply(200,prepare_operations(CAMERA,MOUNT,POLAR,ALIGNMENT))
            polar=path.path.startswith('/pwa/bridge/polar/')
            alignment=path.path.startswith('/pwa/bridge/alignment/')
            mount=path.path.startswith('/pwa/bridge/mount/')
            session=path.path.startswith('/pwa/bridge/session/')
            power=path.path.startswith('/pwa/bridge/power/')
            link=path.path.startswith('/pwa/bridge/mount-link/')
            focus=path.path.startswith('/pwa/bridge/focus/')
            prefix='/pwa/bridge/focus/' if focus else '/pwa/bridge/mount-link/' if link else '/pwa/bridge/power/' if power else '/pwa/bridge/session/' if session else '/pwa/bridge/mount/' if mount else '/pwa/bridge/alignment/' if alignment else '/pwa/bridge/polar/' if polar else '/pwa/bridge/camera/'
            if not path.path.startswith(prefix):return self.reply(405,{'error':'read-only'})
            origin=urlsplit(self.headers.get('Origin',''))
            if origin.scheme not in ['http','https'] or origin.netloc!=self.headers.get('Host'):
                return self.reply(403,{'error':'origin-denied'})
            if self.headers.get('Sec-Fetch-Site') not in [None,'same-origin']:
                return self.reply(403,{'error':'origin-denied'})
            token=self.headers.get('X-Astroberry-CSRF','')
            if not hmac.compare_digest(token.encode(),CAMERA.csrf.encode()):
                return self.reply(403,{'error':'session-expired'})
            allowed=['hold','renew','release','configure','zero','recenter','jog','nudge','measure','start','stop','star-analyze','day-analyze','day-measure','day-start'] if focus else ['scan','pair','forget','repair','connect','disconnect','arm','release','jog','tracking','stop','rotator-arm','rotator-rotate','rotator-zero'] if link else ['shutdown'] if power else ['start','connect','disconnect','stop','cancel'] if session else ['arm','release','limits','park','unpark','goto','cancel'] if mount else ['solve','capture','goto','cancel'] if alignment else ['reset','measure','capture','refresh','capture-refresh','cancel'] if polar else ['arm','release','recover','start','pause','resume','abort','live-start','live-stop','live-zoom','clear']
            if session:allowed.append('profile')
            if path.path[len(prefix):] not in allowed:
                return self.reply(404,{'error':'action-denied'})
            if not power and shutting_down() and path.path[len(prefix):] not in ['abort','cancel','live-stop','release','stop']:
                return self.reply(409,{'error':'system-shutting-down'})
            if self.headers.get('Content-Type','').split(';')[0]!='application/json' or self.headers.get('Transfer-Encoding'):
                return self.reply(415,{'error':'json-required'})
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=8192:return self.reply(413,{'error':'body-too-large'})
            self.connection.settimeout(5)
            body=json.loads(self.rfile.read(size))
        except (ValueError,UnicodeError,TimeoutError):return self.reply(400,{'error':'invalid-request'})
        slots=LINK_SLOTS if link else SLOTS
        if focus and path.path[len(prefix):] in ('nudge','jog','hold'):
            slots=FOCUS_MANUAL_SLOT
        acquired=False
        if not ((link or focus) and path.path[len(prefix):]=='stop' or focus and path.path[len(prefix):] in ('renew','release')):
            if not slots.acquire(blocking=False):return self.reply(429,{'error':'busy'})
            acquired=True
        try:
            if path.path=='/pwa/bridge/session/profile':
                return self.reply(200,EDITOR.command(body))
            result=(FOCUS if focus else MOUNT_LINK if link else POWER if power else SESSION if session else MOUNT if mount else ALIGNMENT if alignment else POLAR if polar else CAMERA).command(path.path[len(prefix):],body)
            return self.reply(200,result)
        except (CameraError,PolarError,FileError) as e:return self.reply(e.status,{'error':e.code})
        except Exception:return self.reply(502,{'error':'command-response-uncertain'})
        finally:
            if acquired:slots.release()
    def deny(self):self.reply(405,{'error':'read-only'})
    do_PUT=do_DELETE=do_PATCH=do_OPTIONS=deny


def main():
    server=ThreadingHTTPServer(('127.0.0.1',8767),Handler)
    server.daemon_threads=True
    GPS_SYNC.start()
    server.serve_forever()


if __name__=='__main__':main()
