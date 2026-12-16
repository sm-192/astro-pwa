#!/usr/bin/env python3
"""Root-owned local broker, fixed helper/actions; PWA stays unprivileged."""
import json,os,pwd,signal,socket,socketserver,struct,subprocess,threading,time,secrets
from xml.sax.saxutils import quoteattr
from pathlib import Path

RUNTIME=Path('/run/astro-mount-link')
HELPER='/usr/local/lib/astroberry-mount/mount_bluetooth.py'
def main():
    uid=pwd.getpwnam('astroberry').pw_uid;mutation=threading.Lock()
    lease_lock=threading.Lock();lease_timer=None;lease_error=None;lease_device=None
    lease_token=None;lease_duration=0;lease_deadline=0;lease_reserved=False
    def stop_motor(device):
        nonlocal lease_error
        try:
            messages=[]
            for group,values in [('TELESCOPE_ABORT_MOTION',{'ABORT':'On'}),
                ('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'}),
                ('TELESCOPE_MOTION_WE',{'MOTION_WEST':'Off','MOTION_EAST':'Off'}),
                ('TELESCOPE_TRACK_STATE',{'TRACK_ON':'Off','TRACK_OFF':'On'})]:
                messages.append('<newSwitchVector device='+quoteattr(device)+' name='+quoteattr(group)+'>'+''.join('<oneSwitch name='+quoteattr(k)+'>'+v+'</oneSwitch>' for k,v in values.items())+'</newSwitchVector>')
            with socket.create_connection(('127.0.0.1',7624),timeout=1) as sock:sock.sendall(('\n'.join(messages)+'\n').encode())
            lease_error=None
        except OSError:lease_error='motor-stop-delivery-failed'
    def register_lease(data):
        nonlocal lease_timer,lease_device,lease_token,lease_duration,lease_deadline,lease_reserved
        device=data.get('device');seconds=data.get('seconds')
        if set(data)-{'device','seconds','reserve'} or type(data.get('reserve',False)) is not bool or not isinstance(device,str) or not 1<=len(device)<=96 or any(ord(c)<32 for c in device):raise ValueError('invalid-motor-lease')
        if type(seconds) not in [int,float] or seconds not in [.4,1,2,10,30]:raise ValueError('invalid-motor-lease')
        with lease_lock:
            if lease_timer and lease_timer.is_alive():raise ValueError('motor-lease-active')
            lease_device=device;lease_token=secrets.token_hex(16);lease_duration=seconds;lease_reserved=data.get('reserve',False)
            duration=seconds+3 if lease_reserved else seconds;lease_deadline=time.monotonic()+duration
            lease_timer=threading.Timer(duration,stop_motor,args=(device,));lease_timer.daemon=True;lease_timer.start()
        return dict(ok=True,independentWatchdog=True,token=lease_token)
    def activate_lease(data):
        nonlocal lease_timer,lease_reserved
        with lease_lock:
            if set(data)!={'token'} or not lease_reserved or data.get('token')!=lease_token or not lease_timer or not lease_timer.is_alive():raise ValueError('invalid-motor-lease')
            remaining=min(lease_duration,lease_deadline-time.monotonic())
            if remaining<=0:raise ValueError('motor-lease-expired')
            lease_timer.cancel();lease_reserved=False
            lease_timer=threading.Timer(remaining,stop_motor,args=(lease_device,));lease_timer.daemon=True;lease_timer.start()
        return dict(ok=True,independentWatchdog=True)
    def cancel_lease():
        nonlocal lease_timer,lease_reserved,lease_token
        with lease_lock:
            if lease_timer:lease_timer.cancel()
            lease_timer=None;lease_reserved=False;lease_token=None
            if lease_device:stop_motor(lease_device)
        return dict(ok=lease_error is None)
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                self.connection.settimeout(45)
                _,peer,_=struct.unpack('3i',self.connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                if peer not in [0,uid]:raise ValueError('peer-denied')
                raw=self.rfile.readline(4097)
                if len(raw)>4096 or not raw.endswith(b'\n'):raise ValueError('invalid-request')
                body=json.loads(raw);action=body.get('action');data=body.get('data',{})
                if set(body)-{'action','data'} or action not in ['status','scan','pair','bind','disconnect','lease','lease-stop','lease-activate']:raise ValueError('action-denied')
                if not isinstance(data,dict):raise ValueError('invalid-request')
                if action=='lease':
                    value=register_lease(data)
                    self.wfile.write(json.dumps(value).encode()+b'\n');return
                if action=='lease-activate':
                    self.wfile.write(json.dumps(activate_lease(data)).encode()+b'\n');return
                if action=='lease-stop':
                    if data:raise ValueError('invalid-request')
                    self.wfile.write(json.dumps(cancel_lease()).encode()+b'\n');return
                if set(data)-{'address','pin'}:raise ValueError('invalid-request')
                lock=mutation if action!='status' else threading.Lock()
                if not lock.acquire(blocking=False):raise ValueError('bluetooth-busy')
                try:
                    result=subprocess.run(['/usr/bin/python3','-B',HELPER,action],input=json.dumps(data),
                        capture_output=True,text=True,timeout=40)
                    if result.returncode or len(result.stdout)>65536:raise ValueError('bluetooth-helper-failed')
                    value=json.loads(result.stdout)
                    if action=='status':value['motorWatchdog']=dict(available=True,error=lease_error)
                finally:lock.release()
            except Exception as e:value=dict(error=str(e) if isinstance(e,ValueError) else 'bluetooth-unavailable')
            try:self.wfile.write(json.dumps(value).encode()+b'\n')
            except (BrokenPipeError,ConnectionResetError):pass
    class Server(socketserver.ThreadingUnixStreamServer):daemon_threads=True
    RUNTIME.mkdir(parents=True,exist_ok=True);path=RUNTIME/'control.sock';path.unlink(missing_ok=True)
    server=Server(str(path),Handler);path.chmod(0o660)
    threading.Thread(target=server.serve_forever,daemon=True).start();stop=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:stop.set());signal.signal(signal.SIGINT,lambda *_:stop.set())
    stop.wait()
    if lease_timer and lease_timer.is_alive():lease_timer.cancel();stop_motor(lease_device)
    server.shutdown();server.server_close();path.unlink(missing_ok=True)
if __name__=='__main__':main()
