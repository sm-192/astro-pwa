"""HTTP fixture on Pi loopback only; no KStars or equipment invoked."""
from pathlib import Path
import sys,threading,urllib.request,urllib.error,json
from unittest.mock import patch
assert sys.platform.startswith('linux'),'Run this HTTP fixture only on the Pi; do not start Windows servers'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import readonly_api as api
server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
base='http://127.0.0.1:'+str(server.server_port)
def request(path,method='GET',headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path,method=method,headers=headers or {}),timeout=3) as response:return response.status,json.loads(response.read())
    except urllib.error.HTTPError as error:return error.code,json.loads(error.read())
try:
    with patch.object(api,'lookup',return_value=None) as lookup:
        assert request('/pwa/bridge/health')[1]['commandsEnabled'] is False
        assert request('/pwa/bridge/catalog?q=M42')[0]==200;lookup.assert_called_once_with('M42')
        for method in ['POST','PUT','DELETE','PATCH','OPTIONS']:
            assert request('/pwa/bridge/catalog?q=M42',method)[0]==405
        assert request('/pwa/bridge/catalog?q=M42&q=M31')[0]==400
        assert request('/pwa/bridge/catalog?method=start')[0]==400
        assert request('/pwa/bridge/command')[0]==404
        assert request('/pwa/bridge/catalog?q=M42',headers={'Origin':'https://foreign.invalid'})[0]==403
        assert request('/pwa/bridge/catalog?q=M42',headers={'Origin':'http://[invalid'})[0]==400
        api.SLOTS.acquire();api.SLOTS.acquire()
        try:assert request('/pwa/bridge/catalog?q=M42')[0]==429
        finally:api.SLOTS.release();api.SLOTS.release()
        lookup.side_effect=ConnectionError('private diagnostic must not leak')
        status,data=request('/pwa/bridge/catalog?q=M42');assert status==503 and 'private' not in str(data)
    print('PASS: read-only methods, isolated paths, query/origin validation, bounded concurrency and sanitized failures')
finally:server.shutdown();server.server_close();thread.join()
