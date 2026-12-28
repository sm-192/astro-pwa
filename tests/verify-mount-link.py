"""Bluetooth/native motion fixtures. No D-Bus, INDI writes, motors or shutdown."""
from pathlib import Path
import sys,time,threading
from types import SimpleNamespace
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from mount_link import NativeMount,MountLink
from mount_bluetooth import select
from operation_gate import OperationGate
from camera_control import CameraError

def rejects(function,code=None):
 try:function()
 except (CameraError,ValueError) as e:
  if code:assert getattr(e,'code',str(e))==code,(e,code)
 else:raise AssertionError('unsafe action accepted')

objects={'/fake':{'org.bluez.Device1':{'Name':'OTHER','Address':'00:00:00:00:00:01'}}}
rejects(lambda:select(objects),'select-one-onstepx')
objects['/onstep']={'org.bluez.Device1':{'Name':'ONSTEPX','Address':'00:00:00:00:00:02'}}
assert select(objects)[0]=='/onstep'
rejects(lambda:select(objects,'00:00:00:00:00:01'),'select-one-onstepx')
import mount_bluetooth as bt
objects['/adapter']={'org.bluez.Adapter1':{}}
target=objects['/onstep']['org.bluez.Device1']
target.update(Paired=True,Connected=True)
blue=Mock();blue.ObjectPath=str
adapter=blue.Interface.return_value
with patch.dict(sys.modules,{'dbus':blue}),patch.object(bt,'managed',return_value=objects),patch.object(bt,'status',return_value={'devices':[]}):
 def forget(body):return bt.execute('forget',body,Mock())
 rejects(lambda:forget({'address':target['Address']}),'disconnect-onstep-first')
 rejects(lambda:forget({'address':'00:00:00:00:00:01'}),'select-one-onstepx')
 target['Connected']=False
 rejects(lambda:forget({}),'select-one-onstepx')
 adapter.RemoveDevice.assert_not_called()
 forget({'address':target['Address']})
 adapter.RemoveDevice.assert_called_once_with('/onstep',timeout=5)

def inventory(**kwargs):
 v={}
 def put(p,values,state='Ok'):v['M',p]=dict(values=values,state=state)
 put('DRIVER_INFO',dict(DRIVER_EXEC='indi_lx200_OnStep'))
 put('CONNECTION',dict(CONNECT='On',DISCONNECT='Off'))
 put('DEVICE_PORT',dict(PORT='/dev/rfcomm0'))
 put('TELESCOPE_PARK',dict(PARK='Off'))
 put('EQUATORIAL_EOD_COORD',dict(RA='0',DEC='0'))
 put('TELESCOPE_TRACK_STATE',dict(TRACK_ON='Off',TRACK_OFF='On'))
 put('TELESCOPE_MOTION_NS',dict(MOTION_NORTH='Off',MOTION_SOUTH='Off'))
 put('TELESCOPE_MOTION_WE',dict(MOTION_WEST='Off',MOTION_EAST='Off'))
 put('TELESCOPE_SLEW_RATE',dict(SLOW='On',MEDIUM='Off',FAST='Off',MAX='Off'))
 put('OnStep Status',{'Error':'None'})
 return v

with patch('mount_link.inventory',side_effect=inventory),patch('mount_link.shutting_down',return_value=False):
 native=NativeMount();assert native.read()['connected'];native.send=Mock();native.initiate=Mock()
 for direction,group,element in [('north','NS','MOTION_NORTH'),('south','NS','MOTION_SOUTH'),('east','WE','MOTION_EAST'),('west','WE','MOTION_WEST')]:
  native.move(direction,0)
  assert native.initiate.call_args.args[0]=='TELESCOPE_MOTION_'+group
  assert native.initiate.call_args.args[1][element]=='On'
 assert not any(call.args[0]=='TELESCOPE_SLEW_RATE' for call in native.send.call_args_list)
 native.move('north',3);assert native.initiate.call_args.args[0]=='TELESCOPE_MOTION_NS'
 rejects(lambda:native.move('north',4),'invalid-bench-rate')
 rejects(lambda:native.move('north',True),'invalid-bench-rate')
 rejects(lambda:native.move('north',0,10),'invalid-bench-duration')
 native.move('east',0,30);assert native.initiate.call_args.args[2]==30
 rejects(lambda:native.move('east',0,31),'invalid-bench-duration')
 native.stop();assert native.send.call_args.args==('TELESCOPE_TRACK_STATE',dict(TRACK_ON='Off',TRACK_OFF='On'))
 with patch('mount_link.inventory',return_value={('sim','DRIVER_INFO'):dict(values={'DRIVER_EXEC':'indi_simulator_telescope'})}):
  rejects(native.read,'select-one-real-onstep-driver')
 unsafe=inventory();unsafe['M','TELESCOPE_PARK']['values']={}
 with patch('mount_link.inventory',return_value=unsafe):rejects(lambda:native.move('north',0),'mount-not-idle-or-parked')
 fault=inventory();fault['M','OnStep Status']['values']['Error']='Below Horizon Limit'
 with patch('mount_link.inventory',return_value=fault):rejects(lambda:native.move('east',0),'onstep-controller-error')

native=NativeMount();native.name='M'
with patch('mount_link.shutting_down',return_value=True),patch('mount_link.socket.create_connection') as connect:
 rejects(lambda:native.send('TELESCOPE_TRACK_STATE',dict(TRACK_ON='On')),'system-shutting-down')
 rejects(lambda:native.send('TELESCOPE_MOTION_NS',dict(MOTION_NORTH='On')),'system-shutting-down')
 rejects(lambda:native.send('CONNECTION',dict(CONNECT='On')),'system-shutting-down')
 connect.assert_not_called()

class FakeObserver:
 def __enter__(self):return self
 def __exit__(self,*args):pass
 def settimeout(self,*args):pass
 def sendall(self,data):assert b'getProperties' in data
 def recv(self,size):return b'<setSwitchVector device="M" name="TELESCOPE_MOTION_WE" state="Busy"><oneSwitch name="MOTION_EAST">On</oneSwitch><oneSwitch name="MOTION_WEST">Off</oneSwitch></setSwitchVector>'
native=NativeMount(lease=Mock(return_value={'token':'fixture'}),activate=Mock());native.name='M';native.send=Mock()
with patch('mount_link.socket.create_connection',return_value=FakeObserver()):
 native.initiate('TELESCOPE_MOTION_WE',dict(MOTION_EAST='On',MOTION_WEST='Off'),2,None)
 native.activate.assert_called_once_with({'token':'fixture'})
 event=threading.Event();event.set();native.send.reset_mock()
 rejects(lambda:native.initiate('TELESCOPE_MOTION_WE',dict(MOTION_EAST='On'),2,event),'cancelled')
 native.send.assert_not_called()

class FakeNative:
 def __init__(self):self.calls=[];self.moving=False;self.tracking=False;self.connected=True;self.ready=True
 def read(self):return dict(connected=self.connected,driverReady=self.ready,moving=self.moving,tracking=self.tracking,parked=False)
 def stop(self):self.calls.append('stop');self.moving=self.tracking=False
 def wait_stopped(self):return self.read()
 def move(self,direction,rate,duration=.4,cancel=None):self.calls.append(('move',direction,rate));self.moving=True
 def track(self,cancel=None):self.calls.append('track');self.tracking=True
camera=SimpleNamespace(arm=None,run=None,live=None)
mount=SimpleNamespace(arm=None,issued_owner=None)
session=SimpleNamespace()
native=FakeNative();link=MountLink(OperationGate(),camera,mount,session,native,helper=Mock())
counter=0
def command(action,**body):
 global counter
 if action in ['arm','jog','tracking']:body.setdefault('epoch',link.control_epoch)
 counter+=1;return link.command(action,dict(requestId=f'fixture-{counter:020}',**body))
with patch('mount_link.shutting_down',return_value=False),patch('mount_link.inventory',return_value={}):
 assert not native.calls,'opening control sent motion'
 address='00:00:00:00:00:02'
 rejects(lambda:command('forget',address=address),'invalid-request')
 rejects(lambda:command('repair',confirmed=True,address=address,pin='x'*17),'invalid-request')
 command('forget',confirmed=True,address=address)
 assert link.worker_done.wait(2) and link.error=='disconnect-onstep-first'
 link.helper.assert_not_called()
 native.connected=False
 device=dict(address=address,name='ONSTEPX',trusted=True,paired=True)
 link.helper.side_effect=[{},dict(devices=[dict(device,address='00:00:00:00:00:03')])]
 command('repair',confirmed=True,address=address)
 assert link.worker_done.wait(2) and link.error=='onstep-not-rediscovered'
 assert link.helper.call_count==2
 link.helper.reset_mock()
 link.helper.side_effect=[{},dict(devices=[device]),dict(devices=[device]),{}]
 command('repair',confirmed=True,address=address)
 assert link.worker_done.wait(2) and not link.error
 command('forget',confirmed=True,address=address)
 assert link.worker_done.wait(2) and not link.error
 assert [c.args for c in link.helper.call_args_list]==[('forget',dict(address=address)),('scan',),('pair',dict(address=address,pin='')),('forget',dict(address=address))]
 assert not native.calls
 link.helper.side_effect=None;link.helper.reset_mock();native.connected=True
 command('jog',direction='north',rate=0);assert link.worker_done.wait(2) and not link.error
 assert ('move','north',0) in native.calls,'connected mount required unlocking'
 native.connected=False;rejects(lambda:command('jog',direction='east',rate=0),'connect-mount-first');native.connected=True
 native.ready=False;rejects(lambda:command('tracking'),'mount-initializing');native.ready=True
 rejects(lambda:command('arm'),'bench-confirmation-required')
 command('arm',benchConfirm='MOTORES EM BANCADA');assert link.tests_enabled
 rejects(lambda:command('jog',direction='bad',rate=0),'invalid-direction')
 response=command('jog',direction='east',rate=0);assert response['accepted']
 deadline=time.monotonic()+2
 while link.state!='idle' and time.monotonic()<deadline:time.sleep(.02)
 assert link.state=='idle' and link.error is None and not native.moving
 assert ('move','east',0) in native.calls and native.calls[-1]=='stop'
 # Opposite click explicitly stops first, without expiring the test session.
 command('jog',direction='north',rate=0,duration=30);time.sleep(.05)
 command('stop',keepEnabled=True)
 deadline=time.monotonic()+2
 while link.state!='idle' and time.monotonic()<deadline:time.sleep(.02)
 assert link.tests_enabled and not native.moving
 command('jog',direction='south',rate=0)
 deadline=time.monotonic()+2
 while link.state!='idle' and time.monotonic()<deadline:time.sleep(.02)
 north=native.calls.index(('move','north',0));south=native.calls.index(('move','south',0))
 assert 'stop' in native.calls[north+1:south] and link.tests_enabled
 rejects(lambda:command('jog',direction='south',rate=0,epoch=link.control_epoch-1),'motor-intent-expired')
 rejects(lambda:command('stop',keepEnabled='yes'),'invalid-request')
 command('tracking');time.sleep(.05);command('stop')
 deadline=time.monotonic()+2
 while link.state!='idle' and time.monotonic()<deadline:time.sleep(.02)
 assert not native.tracking and not native.moving and not link.tests_enabled
 camera.arm={'owner':'fixture'};command('jog',direction='east',rate=0);assert link.worker_done.wait(2) and not link.error;camera.arm=None
 mount.issued_owner=('owner','device');rejects(lambda:command('scan'),'equipment-operation-active');mount.issued_owner=None
 camera.run={'finished':False};rejects(lambda:command('scan'),'capture-active');camera.run=None
 body=dict(requestId='same-request-fixture-001',benchConfirm='MOTORES EM BANCADA',epoch=link.control_epoch)
 link.command('arm',body);before=len(native.calls);link.command('arm',body);assert len(native.calls)==before
 rejects(lambda:link.command('scan',dict(requestId=body['requestId'])),'request-id-reused')
 with patch('mount_link.shutting_down',return_value=True):rejects(lambda:command('scan'),'system-shutting-down')
print('PASS mount link: ONSTEPX-only selection, real driver, RA/DEC mappings, bounded rates/jog, stop/tracking cleanup, direct connected control, capture/ownership/shutdown guards, idempotence; NO hardware')
