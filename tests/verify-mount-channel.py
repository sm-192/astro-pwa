"""Persistent transport and cancellation fixtures; ephemeral fake INDI only."""
import socket,threading,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from indi_mount_channel import MountChannel
from camera_control import CameraError

listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();listener.settimeout(.2)
stop=threading.Event();writes=[];clients=[]
definition=b'<defSwitchVector device="fixture" name="MOTION" state="Idle"><defSwitch name="N">Off</defSwitch><defSwitch name="S">Off</defSwitch></defSwitchVector>'
def server():
 while not stop.is_set():
  try:client,_=listener.accept()
  except socket.timeout:continue
  clients.append(client);client.settimeout(.2)
  with client:
   try:
    while not stop.is_set():
     try:raw=client.recv(65536)
     except socket.timeout:continue
     if not raw:break
     writes.append(raw.decode())
     client.sendall(definition)
   except OSError:pass
thread=threading.Thread(target=server,daemon=True);thread.start();channel=MountChannel(listener.getsockname())
try:
 assert ('fixture','MOTION') in channel.inventory(fresh=True)
 start=time.monotonic()
 for _ in range(100):channel.inventory()
 assert time.monotonic()-start<.3
 event=threading.Event();event.set()
 try:channel.send('<forbidden/>',cancel=event)
 except CameraError as e:assert e.code=='cancelled'
 else:raise AssertionError('cancelled command delivered')
 channel.send('<first/>');channel.send('<stop/>');channel.send('<second/>')
 time.sleep(.1);combined=''.join(writes)
 assert '<forbidden' not in combined and combined.index('<first/>')<combined.index('<stop/>')<combined.index('<second/>')
 assert len(clients)==1
finally:
 channel.close();stop.set();thread.join(1);listener.close()
print('PASS persistent single INDI channel, ordered start/stop writes, cancellation before send, hot reads; fake server only')
