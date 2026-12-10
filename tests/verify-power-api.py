"""Loopback HTTP fixture. All power and equipment effects are mocked."""
import json,sys,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import readonly_api as api
assert sys.platform.startswith('linux')
server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(server.server_port)
def call(path,method='GET',headers=None,data=None):
 try:
  with urllib.request.urlopen(urllib.request.Request(base+path,data=data,method=method,headers=headers or {}),timeout=4) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:return e.code,json.load(e)
try:
 with patch.object(api.POWER,'snapshot',return_value=dict(schemaVersion=1,source='astro-power',battery=None,connected=False,simulated=True)):
  assert call('/pwa/bridge/power/status')[0]==200
  assert call('/pwa/bridge/power/battery')[1]['battery'] is None
  assert call('/pwa/bridge/power/status?write=2')[0]==400
  assert call('/pwa/bridge/power/status',headers={'Origin':'https://foreign.invalid'})[0]==403
  assert call('/pwa/bridge/power/status',headers={'Sec-Fetch-Site':'cross-site'})[0]==403
 headers={'Origin':base,'Content-Type':'application/json','X-Astroberry-CSRF':api.CAMERA.csrf}
 body=json.dumps(dict(requestId='power-fixture-0000001',confirm='DESLIGAR')).encode()
 with patch.object(api.POWER,'command',return_value=dict(ok=True,accepted=True,simulated=True)) as command:
  assert call('/pwa/bridge/power/shutdown','POST',headers,body)[0]==200
  command.assert_called_once()
  assert call('/pwa/bridge/power/cut','POST',headers,body)[0]==404
  assert call('/pwa/bridge/power/shutdown','POST',dict(headers,Origin='https://foreign.invalid'),body)[0]==403
  assert call('/pwa/bridge/power/shutdown','POST',dict(headers,**{'X-Astroberry-CSRF':'wrong'}),body)[0]==403
  assert command.call_count==1
 with patch.object(api,'authorized_prepare',return_value=False),patch.object(api,'prepare_operations') as prepare:
  assert call('/pwa/bridge/power/prepare','POST',{'Content-Length':'2'},b'{}')[0]==403
  prepare.assert_not_called()
 with patch.object(api,'shutting_down',return_value=True),patch.object(api.CAMERA,'command') as camera:
  assert call('/pwa/bridge/camera/start','POST',headers,body)[0]==409
  camera.assert_not_called()
 print('PASS Power HTTP: isolated routes, CSRF/origin, no cut endpoint, private prepare denied, shutdown inhibits new work')
finally:server.shutdown();server.server_close()
