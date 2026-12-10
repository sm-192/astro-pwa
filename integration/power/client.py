"""No I2C access here. Only the dedicated local service owns the bus."""
import json
import socket
from pathlib import Path
from .config import RUNTIME


def request(action='status',payload=None,timeout=3,path=None):
    if not hasattr(socket,'AF_UNIX'):raise OSError('unix-socket-unavailable')
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout);sock.connect(str(path or RUNTIME/'control.sock'))
        data=dict(action=action,**(payload or {}));sock.sendall(json.dumps(data).encode()+b'\n');raw=b''
        while b'\n' not in raw:
            chunk=sock.recv(8192)
            if not chunk or len(raw)+len(chunk)>65536:raise OSError('invalid-power-response')
            raw+=chunk
    result=json.loads(raw.split(b'\n',1)[0])
    # Status legitimately includes error=None or board-unavailable. Only a
    # command rejection envelope is an IPC error, not absent optional hardware.
    if result.get('error') and 'schemaVersion' not in result:raise ValueError(result['error'])
    return result


def status():
    try:return request()
    except (OSError,ValueError,TimeoutError):
        return dict(schemaVersion=1,source='astro-power',available=False,connected=False,
                    simulated=False,battery=None,phase='unavailable',error='power-service-unavailable',lastValidAt=None)


def shutting_down():
    return (RUNTIME/'shutdown-requested').exists()
