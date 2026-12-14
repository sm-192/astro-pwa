"""Power V0.4 fixtures only: no I2C, devices or real shutdown calls."""
import copy
import importlib
import json
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from power.config import DEFAULTS,battery,load_config
from power.protocol import GPS_COMMANDS,MOUNT_COMMANDS,MockBus,RawBus,decode
from power.core import PowerCore
from power.indi import mount_state

c=copy.deepcopy(DEFAULTS);now=[0.0]
with tempfile.TemporaryDirectory() as tmp:
 cfg=Path(tmp)/'config.json'
 for value in [True,9600.0,9601,5999,'9600']:
  cfg.write_text(json.dumps(dict(host_shutdown_mv=value)))
  try:load_config(cfg)
  except ValueError:pass
  else:raise AssertionError('invalid host shutdown threshold accepted')
 for value in [None,9600]:
  cfg.write_text(json.dumps(dict(host_shutdown_mv=value)));assert load_config(cfg)['host_shutdown_mv']==value
assert GPS_COMMANDS=={0:0x10,2:0x11,3:0x12}
assert MOUNT_COMMANDS=={0:0x20,1:0x21,2:0x22}
assert decode([0,56,49,1,2])==dict(power=0,battery_mv=12600,gps=1,mount=2)
for invalid in [[0]*4,[0]*6,[0,0,0,0,0],[3,56,49,0,0],[0,56,49,3,0]]:
 try:decode(invalid)
 except ValueError:pass
 else:raise AssertionError('invalid frame accepted')
assert battery(12600,c)['percent']==100 and battery(9000,c)['percent']==0
assert abs(battery(11400,c)['averageCellVoltage']-3.8)<1e-12
assert battery(11100,c)['percent']==30  # Nonlinear curve, no divider applied again.
assert not battery(12000,c)['individualCellsMeasured']

wire=[]
class Msg(list):pass
class Messages:
 @staticmethod
 def read(address,length):wire.append(('read',address,length));return Msg([0,56,49,2,0])
 @staticmethod
 def write(address,data):wire.append(('write',address,list(data)));return Msg(data)
class SMBus:
 def __init__(self,bus):wire.append(('open',bus))
 def i2c_rdwr(self,*messages):assert len(messages)==1;wire.append(('rdwr',len(messages[0])))
 def close(self):pass
with patch.dict(sys.modules,{'smbus2':types.SimpleNamespace(SMBus=SMBus,i2c_msg=Messages)}):
 try:RawBus(c)
 except ValueError:pass
 else:raise AssertionError('Simulation opened a real bus')
 raw=RawBus(dict(c,mode='real'));assert len(raw.read())==5;raw.write(0x11);raw.write(0x12)
 try:raw.write(2)
 except ValueError:pass
 else:raise AssertionError('Real cut enabled without configuration')
 raw.close()
assert wire==[('open',1),('read',8,5),('rdwr',5),('write',8,[17]),('rdwr',1),('write',8,[18]),('rdwr',1)]

bus=MockBus(c,clock=lambda:now[0]);bus.connected=True
def forbidden():raise AssertionError('Real action in simulation')
core=PowerCore(c,lambda:bus,lambda:(2,2),forbidden,forbidden,clock=lambda:now[0],wall=lambda:1000+now[0])
core.tick();assert core.snapshot()['connected'] and bus.writes==[0x11,0x22]
core.tick();assert bus.writes==[0x11,0x22]  # Changes only.
bus.connected=False;core.tick();assert core.snapshot()['battery'] is None
bus.connected=True;now[0]+=4;core.tick();assert bus.writes[-2:]==[0x11,0x22]  # Resync after reconnect.
now[0]+=6;assert not core.snapshot()['connected']  # Stale != real telemetry.
core.tick();body=dict(action='shutdown',requestId='fixture-shutdown-0001',confirm='DESLIGAR')
first=core.command(body);count=len(bus.writes);assert first['simulated'] and core.phase=='simulated'
assert core.command(body)==first and len(bus.writes)==count
assert bus.writes[-1]==2 and bus.cut_at==now[0]+30
assert core.trace[-1]=='late-cut-simulated'
reboot_bus=MockBus(c);reboot_bus.connected=True
reboot_core=PowerCore(c,lambda:reboot_bus,prepare=forbidden,poweroff=forbidden)
reboot_core.tick();reboot_core.command(dict(action='system-prepare'))
assert 1 not in reboot_bus.writes and 2 not in reboot_bus.writes
assert reboot_core.phase=='quiesced-simulated'
for data in [dict(action='cut'),dict(action='shutdown',requestId='short'),dict(action='indicators',gpsFix=3,mount=2)]:
 try:core.command(data)
 except ValueError:pass
 else:raise AssertionError('Unsafe command accepted')

bus=MockBus(c,clock=lambda:now[0]);bus.connected=True;bus.mv=9500
low=PowerCore(c,lambda:bus,prepare=forbidden,poweroff=forbidden,clock=lambda:now[0])
low.tick();assert low.phase=='idle';now[0]+=9;low.tick();assert low.phase=='idle'
now[0]+=1;low.tick();assert low.phase=='simulated'  # Firmware's 10-second rule.
real=dict(c,mode='real',real_shutdown=True);bus=MockBus(real);bus.connected=True;events=[]
real_core=PowerCore(real,lambda:bus,prepare=lambda:events.append('prepare'),poweroff=lambda:events.append('poweroff'))
real_core.tick();real_core.request_shutdown('pwa');real_core.shutdown_thread.join(2)
assert events==['prepare','poweroff'] and 2 not in bus.writes

# Optional host guard acts on the first valid low reading, not firmware's 10s timer.
events=[];guard_bus=MockBus(real);guard_bus.connected=True;guard_bus.mv=9601
guard=PowerCore(dict(real,host_shutdown_mv=9600),lambda:guard_bus,
    inhibit=lambda:events.append('inhibit'),prepare=lambda:events.append('prepare'),
    poweroff=lambda:events.append('poweroff'))
guard.tick();assert guard.phase=='idle' and events==[]
guard_bus.mv=9600;guard.tick();guard.shutdown_thread.join(2)
assert guard.reason=='battery' and events==['inhibit','prepare','poweroff']
assert guard_bus.writes.count(1)==1 and 2 not in guard_bus.writes
guard.tick();assert events==['inhibit','prepare','poweroff']
sim_guard_bus=MockBus(c);sim_guard_bus.connected=True;sim_guard_bus.mv=9600
sim_guard=PowerCore(dict(c,host_shutdown_mv=9600),lambda:sim_guard_bus,prepare=forbidden,poweroff=forbidden)
sim_guard.tick();assert sim_guard.phase=='idle'
disabled=PowerCore(dict(real,real_shutdown=False),lambda:bus,prepare=forbidden,poweroff=forbidden)
assert not disabled.request_shutdown('pwa')['accepted'] and 2 not in bus.writes
linux_bus=MockBus(real);linux_bus.connected=True;events=[]
linux_core=PowerCore(real,lambda:linux_bus,prepare=lambda:events.append('prepare'),poweroff=forbidden)
linux_core.tick();linux_core.request_shutdown('linux',notify=False,linux=True);linux_core.shutdown_thread.join(2)
assert events==['prepare'] and linux_core.phase=='quiesced' and 1 not in linux_bus.writes and 2 not in linux_bus.writes

# Real Linux shutdown is independent of an absent/disabled board. No I2C factory.
events=[]
standalone=PowerCore(dict(real,board_enabled=False),forbidden,
    inhibit=lambda:events.append('inhibit'),prepare=lambda:events.append('prepare'),
    poweroff=lambda:events.append('poweroff'))
standalone.tick();assert standalone.snapshot()['battery'] is None
assert standalone.snapshot()['boardEnabled'] is False
reply=standalone.command(dict(action='shutdown',confirm='DESLIGAR',requestId='standalone-fixture-001'))
standalone.shutdown_thread.join(2)
assert reply['accepted'] and not reply['simulated']
assert events==['inhibit','prepare','poweroff']
standalone.command(dict(action='shutdown',confirm='DESLIGAR',requestId='standalone-fixture-001'))
assert events==['inhibit','prepare','poweroff']

from unittest.mock import MagicMock
from power.client import request
fake_socket=MagicMock();fake_socket.__enter__.return_value=fake_socket
fake_socket.recv.return_value=b'{"schemaVersion":1,"available":true,"connected":false,"error":"board-unavailable"}\n'
with patch('power.client.socket.socket',return_value=fake_socket),patch('power.client.socket.AF_UNIX',1,create=True):
 assert request()['available'] is True  # Missing optional board is not a failed IPC service.

def vectors(eq='Ok',tracking='On',connected='On'):
 return {('M','CONNECTION'):dict(values={'CONNECT':connected}),('M','EQUATORIAL_EOD_COORD'):dict(state=eq,values={}),('M','TELESCOPE_TRACK_STATE'):dict(values={'TRACK_ON':tracking})}
assert mount_state(vectors('Busy','On'),'M')==2
assert mount_state(vectors(),'M')==1
assert mount_state(vectors(tracking='Off'),'M')==0
assert mount_state(vectors(connected='Off'),'M')==0
assert mount_state({},'M')==0

if sys.platform.startswith('linux'):
 from power.late import late_cut
 from unittest.mock import Mock
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp);cfg=root/'config.json';cfg.write_text(json.dumps(real));runtime=root/'run'
  fake=MockBus(real,clock=lambda:now[0]);fake.connected=True;factory=Mock(return_value=fake)
  for action in ['reboot','halt','kexec']:
   assert late_cut(action,config_path=root/'nonexistent',factory=factory,runtime=runtime).startswith('skipped-')
  factory.assert_not_called()
  cfg.write_text(json.dumps(dict(real,board_enabled=False)))
  assert late_cut('poweroff',cfg,forbidden,runtime)=='cut-disabled'
  cfg.write_text(json.dumps(real))
  with patch('power.late.os.geteuid',return_value=0),patch('power.late.final_stage',return_value=False):
   assert late_cut('poweroff',cfg,factory,runtime)=='not-final-system-shutdown'
   factory.assert_not_called()
  with patch('power.late.os.geteuid',return_value=0),patch('power.late.final_stage',return_value=True):
   assert late_cut('poweroff',cfg,factory,runtime)=='cut-authorized-30-seconds'
   assert fake.writes==[1,2]
   assert late_cut('poweroff',cfg,factory,runtime)=='already-authorized'
   assert fake.writes==[1,2]
  cfg.write_text(json.dumps(c));assert late_cut('poweroff',cfg,forbidden,runtime)=='cut-disabled'
print('PASS Power V0.4: raw 5-byte/read and 1-byte/write, correct LEDs, curve, stale/recovery, low battery, idempotence, simulation isolation, no early cut, reboot safety')
