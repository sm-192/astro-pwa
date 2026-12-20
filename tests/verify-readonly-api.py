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
def request(path,method='GET',headers=None,body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path,method=method,headers=headers or {},data=body),timeout=3) as response:return response.status,json.loads(response.read())
    except urllib.error.HTTPError as error:return error.code,json.loads(error.read())
try:
    with patch.object(api.GPS,'snapshot',return_value={'source':'gpsd','state':'searching','used':0,'visible':4,'simulated':False}) as gps:
        status,data=request('/pwa/bridge/gps')
        assert status==200 and data['used']==0 and data['visible']==4
        gps.assert_called_once()
        assert request('/pwa/bridge/gps?command=anything')[0]==400
        assert request('/pwa/bridge/gps',headers={'Origin':'https://foreign.invalid'})[0]==403
        assert request('/pwa/bridge/gps',headers={'Sec-Fetch-Site':'cross-site'})[0]==403
        assert request('/pwa/bridge/gps','POST')[0]==405
        gps.assert_called_once()
    with patch.object(api.GPS,'observer_snapshot',return_value={'source':'gpsd','observer':None}) as observer:
        assert request('/pwa/bridge/gps/observer')[0]==200
        observer.assert_called_once()
        assert request('/pwa/bridge/gps/observer?device=anything')[0]==400
        assert request('/pwa/bridge/gps/observer',headers={'Sec-Fetch-Site':'cross-site'})[0]==403
        observer.assert_called_once()
    with patch.object(api,'lookup',return_value=None) as lookup:
        assert request('/pwa/bridge/health')[1]['commandsEnabled']==['camera','mount','session']
        assert request('/pwa/bridge/health')[1]['mountCommandsEnabled'] is True
        assert request('/pwa/bridge/catalog?q=M42')[0]==200;lookup.assert_called_once_with('M42')
        for method in ['PUT','DELETE','PATCH','OPTIONS']:
            assert request('/pwa/bridge/catalog?q=M42',method)[0]==405
        assert request('/pwa/bridge/catalog','POST')[0]==405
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
    headers={'Origin':base,'Content-Type':'application/json','X-Astroberry-CSRF':api.CAMERA.csrf}
    body=json.dumps(dict(requestId='request-fixture-000001',camera='Fake Camera')).encode()
    with patch.object(api.CAMERA,'command',return_value={'ok':True}) as command:
        assert request('/pwa/bridge/camera/arm','POST',headers,body)[0]==200
        command.assert_called_once()
        command.reset_mock()
        recovery_body=json.dumps(dict(requestId='recover-http-fixture-0001',camera='Fake Camera',sessionId='recorded-session')).encode()
        assert request('/pwa/bridge/camera/recover','POST',headers,recovery_body)[0]==200
        command.assert_called_once_with('recover',json.loads(recovery_body));command.reset_mock()
        assert request('/pwa/bridge/camera/recover','POST',dict(headers,**{'X-Astroberry-CSRF':'wrong'}),recovery_body)[0]==403
        assert request('/pwa/bridge/camera/recover','POST',dict(headers,Origin='https://foreign.invalid'),recovery_body)[0]==403
        command.assert_not_called()
        zoom_body=json.dumps(dict(requestId='zoom-http-fixture-0001',camera='Fake Camera',zoom=5)).encode()
        assert request('/pwa/bridge/camera/live-zoom','POST',headers,zoom_body)[0]==200
        command.assert_called_once_with('live-zoom',json.loads(zoom_body))
        command.reset_mock()
        assert request('/pwa/bridge/camera/live-zoom','POST',dict(headers,**{'X-Astroberry-CSRF':'wrong'}),zoom_body)[0]==403
        assert request('/pwa/bridge/camera/live-zoom','POST',dict(headers,Origin='https://foreign.invalid'),zoom_body)[0]==403
        command.assert_not_called()
        for extra in [{'Origin':'https://foreign.invalid'},{'X-Astroberry-CSRF':'wrong'},
                      {'Sec-Fetch-Site':'cross-site'},{'Content-Type':'text/plain'}]:
            assert request('/pwa/bridge/camera/start','POST',dict(headers,**extra),body)[0] in [403,415]
        assert request('/pwa/bridge/camera/start','POST',headers,b'{broken')[0]==400
        assert request('/pwa/bridge/camera/goto','POST',headers,body)[0]==404
        assert request('/pwa/bridge/camera/start','POST',headers,b'x'*8193)[0]==413
        command.assert_not_called()
    with patch.object(api.SESSION,'snapshot',return_value={'schemaVersion':1,'source':'ekos-session','realOnly':True}) as snapshot:
        assert request('/pwa/bridge/session')[1]['realOnly'] is True
        snapshot.assert_called_once()
    with patch.object(api.SESSION,'command',return_value={'ok':True}) as command:
        assert request('/pwa/bridge/session/start','POST',headers,body)[0]==200
        command.assert_called_once_with('start',json.loads(body))
        command.reset_mock()
        assert request('/pwa/bridge/session/start','POST',dict(headers,**{'X-Astroberry-CSRF':'wrong'}),body)[0]==403
        assert request('/pwa/bridge/session/start','POST',dict(headers,Origin='https://foreign.invalid'),body)[0]==403
        assert request('/pwa/bridge/session/rpc','POST',headers,body)[0]==404
        command.assert_not_called()
    with patch.object(api.EDITOR.store,'catalog',return_value={'items':[]}),patch.object(api.EDITOR,'command',return_value={'ok':True}) as edit:
        assert request('/pwa/bridge/session/profiles')[1]['items']==[]
        for extra in [{'Origin':'https://foreign.invalid'},{'X-Astroberry-CSRF':'wrong'},{'Sec-Fetch-Site':'cross-site'}]:
            assert request('/pwa/bridge/session/profile','POST',dict(headers,**extra),body)[0]==403
        edit.assert_not_called()
        assert request('/pwa/bridge/session/profile','POST',headers,body)[0]==200
        edit.assert_called_once_with(json.loads(body))
    print('PASS: catalog read-only; camera/session allowlists, origin/CSRF/JSON validation, bounded concurrency, sanitized errors')
finally:server.shutdown();server.server_close();thread.join()
