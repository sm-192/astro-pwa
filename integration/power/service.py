import fcntl
import json
import logging
import os
import secrets
import signal
import socket
import socketserver
import struct
import subprocess
import threading
import time
import urllib.request
from .config import load_config,RUNTIME
from .protocol import RawBus,MockBus
from .core import PowerCore
from .indi import inventory,mount_state,stop_devices
from .diagnostics import record_shutdown,previous_shutdown

LOG=logging.getLogger('astro-power')


def request_poweroff(runner=None):
    runner=runner or subprocess.run
    commands=[['/usr/bin/systemctl','--no-block','start','poweroff.target'],
              ['/usr/bin/systemctl','--no-block','poweroff']]
    for index,command in enumerate(commands):
        try:
            runner(command,check=True,timeout=5,capture_output=True,text=True)
            return
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError):
            LOG.error('Poweroff backend %d failed',index+1)
            if index==len(commands)-1:raise


class RealIndicators:
    def __init__(self,c):
        from gps_status import GPSMonitor
        self.gps=GPSMonitor(authorized=lambda:True);self.c=c
    def __call__(self):
        try:fix=self.gps.snapshot().get('fix') or 0
        except Exception:fix=0
        try:
            name=self.c['mount_device']
            def ready(v):
                connection=v.get((name,'CONNECTION'),{}).get('values',{}).get('CONNECT')
                return connection=='Off' or connection=='On' and all((name,p) in v for p in ['EQUATORIAL_EOD_COORD','TELESCOPE_TRACK_STATE'])
            mount=mount_state(inventory(name,wait_seconds=2,ready=ready),name)
        except Exception:mount=0
        return fix if fix in [2,3] else 0,mount


def inhibit():
    # One-way inhibition until a real reboot/poweroff. Never created in simulation.
    marker=RUNTIME/'shutdown-requested';marker.write_text('shutdown\n');marker.chmod(0o644)


def prepare(c,token):
    inhibit()
    req=urllib.request.Request(c['prepare_url'],data=b'{}',method='POST',
        headers={'Content-Type':'application/json','X-Astro-Power-Token':token})
    try:
        with urllib.request.urlopen(req,timeout=12) as response:
            result=json.load(response)
        if not result.get('ok'):LOG.warning('PWA quiescence not confirmed; using INDI stop fallback')
    except Exception:LOG.warning('PWA bridge unavailable during quiescence; using independent INDI fallback')
    try:LOG.info('INDI shutdown stop vectors sent: %d',stop_devices())
    except Exception:LOG.warning('INDI unavailable during shutdown; Linux will stop remaining services')
    os.sync()


def serve(config_path=None):
    c=load_config() if config_path is None else load_config(config_path)
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    RUNTIME.mkdir(parents=True,exist_ok=True)
    lock=(RUNTIME/'i2c.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    token=secrets.token_hex(32);path=RUNTIME/'prepare-token';path.write_text(token);path.chmod(0o640)
    mock=MockBus(c) if c['mode']=='simulation' else None
    factory=(lambda:mock) if mock else (lambda:RawBus(c))
    indicators=(lambda:(0,0)) if mock else RealIndicators(c)
    core=PowerCore(c,factory,indicators,lambda:prepare(c,token),
        request_poweroff,event=LOG.warning,inhibit=inhibit,record=record_shutdown)
    core.previous_shutdown=previous_shutdown()
    if (RUNTIME/'shutdown-requested').exists():
        core.phase='failed';core.error='shutdown-recovery-required'
        LOG.error('Previous shutdown inhibited operations; manual recovery or reboot required')

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(22)
            try:
                _,uid,_=struct.unpack('3i',self.connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                if uid not in [0,os.getuid(),c['application_uid']]:raise ValueError('peer-denied')
                raw=self.rfile.readline(8193)
                if len(raw)>8192 or not raw.endswith(b'\n'):raise ValueError('request-too-large')
                data=json.loads(raw)
                if not isinstance(data,dict):raise ValueError('invalid-request')
                if data.get('action')=='system-prepare' and (uid!=0 or data.get('confirm')!='SYSTEM-SHUTDOWN'):raise ValueError('system-prepare-root-only')
                result=core.command(data)
            except (ValueError,OSError,TimeoutError):result=dict(error='power-command-rejected')
            try:self.wfile.write(json.dumps(result,allow_nan=False).encode()+b'\n')
            except (BrokenPipeError,ConnectionResetError):pass

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads=True
    socket_path=RUNTIME/'control.sock';socket_path.unlink(missing_ok=True)
    server=Server(str(socket_path),Handler);socket_path.chmod(0o660)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    stop=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:stop.set());signal.signal(signal.SIGINT,lambda *_:stop.set())
    LOG.info('Power Control V0.4 mode=%s real_shutdown=%s',c['mode'],c['real_shutdown'])
    try:
        while not stop.is_set():
            try:core.tick()
            except Exception:LOG.exception('Power cycle failed')
            stop.wait(c['poll_seconds'])
    finally:
        server.shutdown();server.server_close();socket_path.unlink(missing_ok=True)
        if core.bus:core.bus.close()
        lock.close()
