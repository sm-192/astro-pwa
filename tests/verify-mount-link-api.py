"""Local HTTP fixture: all mount effects mocked, no motor/Bluetooth commands."""
import json,sys,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import readonly_api as api
server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(server.server_port)
def call(path,method='GET',headers=None,data=None):
 try:
  with urllib.request.urlopen(urllib.request.Request(base+path,data=data,method=method,headers=headers or {}),timeout=5) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:return e.code,json.load(e)
try:
 with patch.object(api.MOUNT_LINK,'snapshot',return_value=dict(source='onstep-link',state='idle')):
  assert call('/pwa/bridge/mount-link')[0]==200
  assert call('/pwa/bridge/mount-link?rpc=1')[0]==400
  assert call('/pwa/bridge/mount-link',headers={'Origin':'https://foreign.invalid'})[0]==403
  assert call('/pwa/bridge/mount-link',headers={'Sec-Fetch-Site':'cross-site'})[0]==403
 headers={'Origin':base,'Content-Type':'application/json','X-Astroberry-CSRF':api.CAMERA.csrf}
 body=json.dumps(dict(requestId='fixture-request-000001',direction='east',rate=0)).encode()
 with patch.object(api.MOUNT_LINK,'command',return_value={'ok':True}) as command:
  assert call('/pwa/bridge/mount-link/jog','POST',headers,body)[0]==200
  command.assert_called_once_with('jog',json.loads(body));command.reset_mock()
  for action in ['forget','repair']:
   request=json.dumps(dict(requestId='fixture-renew-000001',confirmed=True,address='00:00:00:00:00:02')).encode()
   path='/pwa/bridge/mount-link/'+action
   assert call(path,'POST',dict(headers,Origin='https://foreign.invalid'),request)[0]==403
   assert call(path,'POST',headers,request)[0]==200
   command.assert_called_once_with(action,json.loads(request));command.reset_mock()
  zero=json.dumps(dict(requestId='fixture-zero-api-00001',zeroConfirm='DEFINIR ZERO',epoch=1)).encode()
  assert call('/pwa/bridge/mount-link/rotator-zero','POST',headers,zero)[0]==200
  command.assert_called_once_with('rotator-zero',json.loads(zero));command.reset_mock()
  for extra in [{'Origin':'https://foreign.invalid'},{'X-Astroberry-CSRF':'wrong'},{'Sec-Fetch-Site':'cross-site'},{'Content-Type':'text/plain'}]:
   assert call('/pwa/bridge/mount-link/jog','POST',dict(headers,**extra),body)[0] in [403,415]
  assert call('/pwa/bridge/mount-link/rpc','POST',headers,body)[0]==404
  command.assert_not_called()
  with patch.object(api,'shutting_down',return_value=True):
   assert call('/pwa/bridge/mount-link/jog','POST',headers,body)[0]==409
   command.assert_not_called()
   assert call('/pwa/bridge/mount-link/stop','POST',headers,body)[0]==200
  command.reset_mock()
  with patch.object(api,'LINK_SLOTS') as slots:
   slots.acquire.return_value=False
   assert call('/pwa/bridge/mount-link')[0]==429
   assert call('/pwa/bridge/mount-link/jog','POST',headers,body)[0]==429
   assert call('/pwa/bridge/mount-link/stop','POST',headers,body)[0]==200
   command.assert_called_once()
 print('PASS mount link HTTP: isolated GET/POST, same-origin/CSRF/JSON, allowlist, shutdown denies new motion but permits stop; NO hardware')
finally:server.shutdown();server.server_close()
