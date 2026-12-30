"""Loopback HTTP fixture: every focus adapter call is mocked, no hardware."""
from pathlib import Path
import json
import sys
import threading
import urllib.error
import urllib.request
from unittest.mock import patch
assert sys.platform.startswith('linux')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
import readonly_api as api
server = api.ThreadingHTTPServer(('127.0.0.1', 0), api.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
base = 'http://127.0.0.1:'+str(server.server_port)


def request(path, method='GET', headers=None, body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path, method=method,
                headers=headers or {}, data=body), timeout=3) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


try:
    headers = {'Origin': base, 'Content-Type': 'application/json', 'X-Astroberry-CSRF': api.CAMERA.csrf}
    body = json.dumps(dict(requestId='focus-http-fixture-0001')).encode()
    with patch.object(api.FOCUS, 'snapshot', return_value=dict(state='idle', active=False)) as snapshot, \
         patch.object(api.FOCUS, 'command', return_value=dict(accepted=True)) as command, \
         patch.object(api, 'shutting_down', return_value=False):
        assert request('/pwa/bridge/focus')[0] == 200
        snapshot.assert_called_once()
        command.assert_not_called()
        assert request('/pwa/bridge/focus?move=1')[0] == 400
        assert request('/pwa/bridge/focus', headers={'Sec-Fetch-Site': 'cross-site'})[0] == 403
        for action in ['hold','renew','release','configure', 'zero', 'recenter', 'jog', 'nudge', 'measure', 'start', 'stop', 'star-analyze','day-analyze', 'day-measure', 'day-start']:
            command.reset_mock()
            assert request('/pwa/bridge/focus/'+action, 'POST', headers, body)[0] == 200
            command.assert_called_once_with(action, json.loads(body))
            command.reset_mock()
            for bad in [dict(headers, Origin='https://other.invalid'), dict(headers, **{'X-Astroberry-CSRF': 'wrong'}), dict(headers, **{'Content-Type': 'text/plain'})]:
                assert request('/pwa/bridge/focus/'+action, 'POST', bad, body)[0] in [403, 415]
            command.assert_not_called()
        assert request('/pwa/bridge/focus/generic', 'POST', headers, body)[0] == 404
        assert request('/focus/start', 'POST', headers, body)[0] == 405
        api.SLOTS.acquire(); api.SLOTS.acquire()
        try:
            assert request('/pwa/bridge/focus/start', 'POST', headers, body)[0] == 429
            assert request('/pwa/bridge/focus')[0] == 200
            for manual in ('nudge','jog','hold'):
                assert request('/pwa/bridge/focus/'+manual, 'POST', headers, body)[0] == 200
            with api.FOCUS_MANUAL_SLOT, api.FOCUS_READ_SLOTS, api.FOCUS_READ_SLOTS:
                assert request('/pwa/bridge/focus')[0] == 429
                assert request('/pwa/bridge/focus/nudge','POST',headers,body)[0] == 429
                for urgent in ['stop','renew','release']:
                    assert request('/pwa/bridge/focus/'+urgent, 'POST', headers, body)[0] == 200
        finally:
            api.SLOTS.release(); api.SLOTS.release()
        with patch.object(api, 'shutting_down', return_value=True):
            assert request('/pwa/bridge/focus/start', 'POST', headers, body)[0] == 409
            assert request('/pwa/bridge/focus/stop', 'POST', headers, body)[0] == 200
    print('PASS: API foco isolada, CSRF/origem, allowlist, stop prioritario e shutdown; zero hardware')
finally:
    server.shutdown(); server.server_close()
