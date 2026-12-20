"""Pure fixtures: no D-Bus, network or hardware."""
import sys
from pathlib import Path
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from gps_kstars import GPSSynchronizer, NativeObserver

site=dict(latitude=10., longitude=20., elevation=100., utc=1796169600000., fix=3, timeSource='gpsd')
gps=Mock();gps.observer_snapshot.return_value=dict(observer=site)
native=Mock(owner=':1.fixture');native.idle.return_value=True
native.location.return_value=dict(site)
safe=Mock(return_value=True);now=[10.]
reservations=Mock(side_effect=lambda _:nullcontext())
sync=GPSSynchronizer(gps,SimpleNamespace(hold=reservations),safe,native=lambda:native,clock=lambda:now[0])
sync.tick();assert sync.snapshot()['state']=='synchronized';native.apply.assert_called_once()
sync.tick();native.apply.assert_called_once()  # GPS jitter does not reset time repeatedly.
assert reservations.call_count==1  # Unchanged read-only polling never owns the motors.
safe.return_value=False;sync.tick();assert sync.snapshot()['state']=='waiting-idle'
safe.return_value=True;native.idle.return_value=False;sync.tick();assert sync.snapshot()['state']=='waiting-idle'
native.idle.return_value=True
for bad in [None,dict(site,fix=2),dict(site,timeSource='pi-clock'),dict(site,elevation=None),dict(site,latitude=float('nan'))]:
 gps.observer_snapshot.return_value=dict(observer=bad);sync.tick();assert sync.snapshot()['state']=='waiting-gps'
native.apply.assert_called_once()
gps.observer_snapshot.return_value=dict(observer=site);now[0]+=901
sync.tick();assert native.apply.call_count==2
native.owner=':1.new';sync.tick();assert native.apply.call_count==3
assert set(sync.snapshot())=={'state','source','automatic'}
# Exercise native adapter with typed fake D-Bus and timezone rollover.
adapter=object.__new__(NativeObserver);adapter.dbus=SimpleNamespace(Double=float,Int32=int)
adapter.root=Mock();adapter.root.setGPSLocation.return_value=True
adapter.location=lambda:dict(site,tz=-3)
adapter.idle=lambda:True;adapter.owner=':1.fixture';adapter.bus=Mock()
adapter.apply(site)
args=adapter.root.setLocalTime.call_args.args
assert args==(2026,12,1,21,0,0),args
adapter.bus.get_object.return_value.start.assert_called_once()
print('PASS GPS native guards, no-fix/2D/UTC, session deferral, throttling, owner changes, timezone rollover, private status')

# Real adapter guard exercised against a fake D-Bus inventory, never hardware.
states={'ekosStatus':2,'indiStatus':2,'Scheduler.status':0,'Capture.status':0,
        'Focus.status':0,'Align.status':0,'Guide.status':0,'Mount.slewStatus':0,
        'Mount.meridianFlipStatus':0}
class Proxy:
 def __init__(self,path):self.module=path.rsplit('/',1)[-1]
 def Get(self,interface,name,**kwargs):return states[name if self.module=='Ekos' else self.module+'.'+name]
 def Introspect(self,**kwargs):return '<node>'+''.join('<node name="'+m+'"/>' for m in ['Scheduler','Capture','Focus','Align','Guide','Mount'])+'</node>'
 def getDevices(self,**kwargs):return ['Camera','Mount']
 def getProperties(self,name,**kwargs):return [name+'.'+g+'.VALUE' for g in ['CONNECTION','CCD_EXPOSURE'] if name=='Camera'] or ['Mount.'+g+'.VALUE' for g in ['CONNECTION','EQUATORIAL_EOD_COORD','TELESCOPE_TRACK_STATE']]
 def getPropertyState(self,name,group,**kwargs):return device_state.get(group,'Ok')
 def getSwitch(self,name,group,switch,**kwargs):return switches.get((group,switch),'On' if switch=='CONNECT' else 'Off')
guard=object.__new__(NativeObserver);guard.owner=':fixture';guard.bus=SimpleNamespace(get_object=lambda owner,path,**kw:Proxy(path))
device_state={};switches={}
with patch.object(Proxy,'getProperties',lambda self,name,**kwargs:[name+'.'+g+'.VALUE' for g in ['CONNECTION','CCD_EXPOSURE','CCD_VIDEO_STREAM']]):
 switches[('CCD_VIDEO_STREAM','STREAM_ON')]='On'
 device_state['CCD_VIDEO_STREAM']='Busy'
 with patch.object(Proxy,'getDevices',return_value=['Camera']):
  assert not guard.idle()
  assert guard.idle(focus_preview='Camera')
  assert not guard.idle(focus_preview='Foreign')
  device_state['CCD_EXPOSURE']='Busy'
  assert not guard.idle(focus_preview='Camera')
  device_state.pop('CCD_EXPOSURE')
 assert not guard.idle(focus_preview='Camera')
 switches.clear();device_state.clear()
assert guard.idle()  # Connected and truly idle is allowed.
states.update({'indiStatus':1,'Mount.status':0,'Mount.slewStatus':3})
assert not guard.idle() and guard.idle(manual_camera_train=True)
for key,value in [('Mount.status',2),('Mount.slewStatus',2),('Capture.status',2),('Focus.status',5),('indiStatus',3)]:
 old=states[key];states[key]=value;assert not guard.idle(manual_camera_train=True);states[key]=old
device_state['EQUATORIAL_EOD_COORD']='Busy';assert not guard.idle(manual_camera_train=True);device_state.clear()
states.update({'indiStatus':2,'Mount.slewStatus':0})
for key,value in [('ekosStatus',1),('indiStatus',3),('Scheduler.status',2),('Capture.status',2),('Capture.status',4),('Focus.status',5),('Align.status',7),('Guide.status',12),('Mount.slewStatus',2),('Mount.meridianFlipStatus',1)]:
 old=states[key];states[key]=value;assert not guard.idle(),key;states[key]=old
device_state['CCD_EXPOSURE']='Busy';assert not guard.idle();device_state.clear()
switches[('TELESCOPE_TRACK_STATE','TRACK_ON')]='On';assert not guard.idle();switches.clear()
states['ekosStatus']=0;states['indiStatus']=0;assert guard.idle()
gps.observer_snapshot.side_effect=OSError('private-error');sync.tick()
assert sync.snapshot()['state']=='waiting-gps'  # Worker survives transport exceptions.
print('PASS connected idle, native capture/pause/focus/align/guide/scheduler/slew/flip, INDI busy/tracking, receiver failures')

class UnknownProperty(Exception):
 def get_dbus_name(self):return 'org.freedesktop.DBus.Error.UnknownProperty'
class LegacyProxy(Proxy):
 def Get(self,interface,name,**kwargs):
  if (self.module,name) in [('Focus','status'),('Mount','meridianFlipStatus')]:raise UnknownProperty()
  return super().Get(interface,name,**kwargs)
 def status(self,**kwargs):return states['Focus.status']
states.update(ekosStatus=2,indiStatus=2)
states['Mount.status']=0
guard.bus=SimpleNamespace(get_object=lambda owner,path,**kw:LegacyProxy(path))
assert guard.idle()
states['Focus.status']=5;assert not guard.idle();states['Focus.status']=0
for moving in [1,2,3,5]:
 states['Mount.status']=moving;assert not guard.idle()
states['Mount.status']=4;assert guard.idle()
print('PASS legacy KStars Focus status getter and missing flip property: idle/park allowed, focus/tracking/slew/parking/errors blocked')

class UnknownMethod(Exception):
 def get_dbus_name(self):return 'org.freedesktop.DBus.Error.UnknownMethod'
class MultiFocusProxy(LegacyProxy):
 def status(self,*args,**kwargs):
  if not args:raise UnknownMethod()
  return (states['Focus.secondary'] if args[0]=='secondary' else states['Focus.status'],)
states['Focus.secondary']=0
guard.bus=SimpleNamespace(get_object=lambda owner,path,**kw:MultiFocusProxy(path))
with patch('gps_kstars.focus_train_names',return_value=['primary','secondary']):
 assert guard.idle()
 states['Focus.secondary']=5;assert not guard.idle();states['Focus.secondary']=0
print('PASS multi-train Focus enum struct: secondary active focus blocks GPS update too')

# No persisted profile may be queried: only children exported by this KStars.
from gps_kstars import focus_train_names
class ActiveTrainProxy:
 def __init__(self,path):self.path=path
 def Introspect(self,**kwargs):return '<node><node name="8"/></node>'
 def Get(self,iface,name,**kwargs):
  assert self.path.endswith('/8') and name=='name'
  return 'active-primary'
active_bus=SimpleNamespace(get_object=lambda owner,path,**kw:ActiveTrainProxy(path))
assert focus_train_names(active_bus,':1.123')==['active-primary']
class InvalidTrainProxy(ActiveTrainProxy):
 def Introspect(self,**kwargs):return '<node><node name="../other-profile"/></node>'
invalid_bus=SimpleNamespace(get_object=lambda owner,path,**kw:InvalidTrainProxy(path))
try:focus_train_names(invalid_bus,':1.123');raise AssertionError('Invalid live train accepted')
except RuntimeError:pass
print('PASS: focus idle queries only live optical trains, never historical SQLite profiles')
