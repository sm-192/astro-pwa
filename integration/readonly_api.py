"""Loopback bridge: offline catalog GET and explicit camera-only commands."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
import json,threading,hmac
from kstars_catalog import lookup
from camera_control import CameraController,CameraError

SLOTS=threading.BoundedSemaphore(2)
CAMERA=CameraController()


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
        if len(self.path)>1024:return self.reply(414,{'error':'query-too-long'})
        origin=self.headers.get('Origin')
        try:
            if origin and (urlsplit(origin).scheme not in ['http','https'] or urlsplit(origin).netloc!=self.headers.get('Host')):
                return self.reply(403,{'error':'origin-denied'})
            path=urlsplit(self.path)
            if path.scheme or path.netloc:return self.reply(400,{'error':'invalid-path'})
        except ValueError:return self.reply(400,{'error':'invalid-url'})
        if path.path=='/pwa/bridge/health':return self.reply(200,{'schemaVersion':1,'readOnly':False,'commandsEnabled':['camera'],'mountCommandsEnabled':False})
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
    def do_POST(self):
        # No cross-origin writes, HTML form submissions, or generic method routing.
        try:
            path=urlsplit(self.path)
            if path.scheme or path.netloc or path.query:raise ValueError()
            prefix='/pwa/bridge/camera/'
            if not path.path.startswith(prefix):return self.reply(405,{'error':'read-only'})
            origin=urlsplit(self.headers.get('Origin',''))
            if origin.scheme not in ['http','https'] or origin.netloc!=self.headers.get('Host'):
                return self.reply(403,{'error':'origin-denied'})
            if self.headers.get('Sec-Fetch-Site') not in [None,'same-origin']:
                return self.reply(403,{'error':'origin-denied'})
            token=self.headers.get('X-Astroberry-CSRF','')
            if not hmac.compare_digest(token.encode(),CAMERA.csrf.encode()):
                return self.reply(403,{'error':'session-expired'})
            if not path.path.startswith(prefix) or path.path[len(prefix):] not in ['arm','release','start','pause','resume','abort']:
                return self.reply(404,{'error':'action-denied'})
            if self.headers.get('Content-Type','').split(';')[0]!='application/json' or self.headers.get('Transfer-Encoding'):
                return self.reply(415,{'error':'json-required'})
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=8192:return self.reply(413,{'error':'body-too-large'})
            self.connection.settimeout(5)
            body=json.loads(self.rfile.read(size))
        except (ValueError,UnicodeError,TimeoutError):return self.reply(400,{'error':'invalid-request'})
        if not SLOTS.acquire(blocking=False):return self.reply(429,{'error':'busy'})
        try:
            result=CAMERA.command(path.path[len(prefix):],body)
            return self.reply(200,result)
        except CameraError as e:return self.reply(e.status,{'error':e.code})
        except Exception:return self.reply(502,{'error':'command-response-uncertain'})
        finally:SLOTS.release()
    def deny(self):self.reply(405,{'error':'read-only'})
    do_PUT=do_DELETE=do_PATCH=do_OPTIONS=deny


def main():
    server=ThreadingHTTPServer(('127.0.0.1',8767),Handler)
    server.daemon_threads=True
    server.serve_forever()


if __name__=='__main__':main()
