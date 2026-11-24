"""Loopback-only GET API for offline KStars catalog lookup. No write API."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
import json,threading
from kstars_catalog import lookup

SLOTS=threading.BoundedSemaphore(2)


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
        if path.path=='/pwa/bridge/health':return self.reply(200,{'schemaVersion':1,'readOnly':True,'commandsEnabled':False})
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
    def deny(self):self.reply(405,{'error':'read-only'})
    do_POST=do_PUT=do_DELETE=do_PATCH=do_OPTIONS=deny


def main():
    server=ThreadingHTTPServer(('127.0.0.1',8767),Handler)
    server.daemon_threads=True
    server.serve_forever()


if __name__=='__main__':main()
