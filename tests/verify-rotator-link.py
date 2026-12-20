"""Real rotator code with fake INDI channel only; no hardware writes."""
import sys,threading,time,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from mount_link import NativeMount,MountLink,rotator_tolerance
from camera_control import CameraError
from operation_gate import OperationGate
from types import SimpleNamespace
from unittest.mock import patch

class FakeChannel:
 def __init__(self):
  self.condition=threading.Condition();self.sequence=0;self.revisions={};self.sent=[];self.vectors={}
  for p,values in {
   'DRIVER_INFO':{'DRIVER_EXEC':'indi_lx200_OnStep'},'CONNECTION':{'CONNECT':'On'},'DEVICE_PORT':{'PORT':'/dev/rfcomm0'},
   'TELESCOPE_PARK':{'PARK':'Off'},'EQUATORIAL_EOD_COORD':{'RA':'0','DEC':'0'},'TELESCOPE_TRACK_STATE':{'TRACK_ON':'Off'},
   'TELESCOPE_MOTION_NS':{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'},'TELESCOPE_MOTION_WE':{'MOTION_EAST':'Off','MOTION_WEST':'Off'},
   'TELESCOPE_SLEW_RATE':{'0':'On'},'OnStep Status':{'Error':'None'},'SYNC_ROTATOR_ANGLE':{'ANGLE':'0'},'ROTATOR_ABORT_MOTION':{'ABORT':'Off'},'ABS_ROTATOR_ANGLE':{'ANGLE':'0'}}.items():
   self.vectors['fixture',p]=dict(values=values,state='Ok',limits={})
  self.vectors['fixture','ABS_ROTATOR_ANGLE']['limits']={'ANGLE':dict(min='-90',max='90',step='10')}
 def inventory(self,**kwargs):return self.vectors
 def send(self,xml,cancel=None):
  if cancel and cancel.is_set():raise CameraError('cancelled')
  self.sent.append(xml);v=ET.fromstring(xml)
  if v.get('name') in ['ABS_ROTATOR_ANGLE','SYNC_ROTATOR_ANGLE']:
   with self.condition:
    self.sequence+=1;self.revisions['fixture','ABS_ROTATOR_ANGLE']=self.sequence
    self.vectors['fixture','ABS_ROTATOR_ANGLE']['values']['ANGLE']=v[0].text
    self.vectors['fixture','ABS_ROTATOR_ANGLE']['state']='Ok'
    self.revisions['fixture',v.get('name')]=self.sequence
    self.vectors['fixture',v.get('name')]['state']='Ok'
    self.condition.notify_all()

c=FakeChannel();n=NativeMount(channel=c,lease=Mock(return_value={'token':'fixture'}),activate=Mock())
assert abs(29+52/60-30)<rotator_tolerance(.50625)
assert rotator_tolerance(float('nan'))==.1 and rotator_tolerance(None)==.1
assert rotator_tolerance(180)==.5
assert n.read()['rotator']['supported']
n.rotate(30,threading.Event());assert len(c.sent)==1 and 'newNumberVector' in c.sent[0] and '>30<' in c.sent[0]
n.lease.assert_called_once_with(30,kind='rotator');n.activate.assert_called_once()
for bad in [True,91,-91,float('nan'),float('inf')]:
 try:n.rotate(bad,threading.Event())
 except CameraError as e:assert e.code=='invalid-rotator-angle'
 else:raise AssertionError('unsafe angle accepted')
assert len(c.sent)==1
cancel=threading.Event();cancel.set()
try:n.rotate(20,cancel)
except CameraError as e:assert e.code=='cancelled'
else:raise AssertionError('cancelled rotation sent')
assert len(c.sent)==1
n.stop();assert any('ROTATOR_ABORT_MOTION' in x for x in c.sent)
c.vectors['fixture','OnStep Status']['values']['Error']='Meridian Limit (W) Exceeded'
c.vectors['fixture','ABS_ROTATOR_ANGLE']['state']='Alert'
n.rotate(15,threading.Event())
assert '>15<' in c.sent[-1], 'independent rotator blocked by RA meridian or previous rejection'
for error,angle in [('Below Horizon Limit',16),('Above Overhead Limit',17)]:
 c.vectors['fixture','OnStep Status']['values']['Error']=error
 n.rotate(angle,threading.Event())
 assert '>'+str(angle)+'<' in c.sent[-1]
c.vectors['fixture','OnStep Status']['values']['Error']='Motor/Driver Fault'
before=len(c.sent)
try:n.rotate(18,threading.Event())
except CameraError as e:assert e.code=='onstep-controller-error'
else:raise AssertionError('hardware fault allowed')
assert len(c.sent)==before
c.vectors['fixture','ABS_ROTATOR_ANGLE']['state']='Ok'
c.vectors['fixture','OnStep Status']['values']['Error']='None'
helper=Mock(return_value={'ok':True,'independentWatchdog':True,'token':'fixture'})
link=MountLink(OperationGate(),SimpleNamespace(arm=None,run=None,live=None),SimpleNamespace(arm=None,issued_owner=None),SimpleNamespace(),n,helper)
with patch('mount_link.shutting_down',return_value=False):
 link.command('rotator-arm',dict(requestId='fixture-rotator-arm-00001',rotatorConfirm='ROTACIONADOR LIVRE',epoch=link.control_epoch))
 assert link.rotator_enabled and not link.tests_enabled
 link.command('rotator-rotate',dict(requestId='fixture-rotator-angle-0001',angle=-30,epoch=link.control_epoch))
 assert link.worker_done.wait(2) and link.state=='idle' and link.error is None
 assert any('>-30<' in x for x in c.sent)
 assert not any('ROTATOR_HOME' in x for x in c.sent)
 link.command('stop',dict(requestId='fixture-rotator-stop-00001'))
 assert not link.rotator_enabled and not link.tests_enabled
print('PASS rotator: actual code, explicit absolute angle, driver limits +/-90, finite values, independent lease, cancelled start, abort; fake INDI only')

# Reconnection must allow the initial hardware poll to finish. Repeated STOPs
# cancel the cooperative poll and would prevent the new readiness barrier.
disconnected=dict(connected=False,port='/dev/rfcomm0')
initializing=dict(connected=True,port='/dev/rfcomm0',driverReady=False,tracking=False,moving=False)
ready=dict(initializing,driverReady=True)
connection=NativeMount()
connection.read=Mock(side_effect=[disconnected,initializing,initializing,initializing,ready])
connection.send=Mock();connection.stop=Mock()
with patch('mount_link.time.sleep'):
 assert connection.connect()['driverReady']
connection.stop.assert_called_once()
print('PASS reconnect: STOP once, then wait for fresh driver readiness; no hardware')

connection.read=Mock(side_effect=[dict(connected=True),dict(connected=False)])
connection.wait_stopped=Mock(return_value=ready)
with patch('mount_link.time.sleep'):
 connection.disconnect()
assert connection.read.call_count==2
assert all(call.kwargs==dict(fresh=True) for call in connection.read.call_args_list)
print('PASS disconnect: wait for asynchronous connection Off, no stale-cache error; no hardware')

# Zero uses SYNC, never a target movement; capture/arming/confirmation stay enforced.
c=FakeChannel();c.vectors['fixture','ABS_ROTATOR_ANGLE']['values']['ANGLE']='35'
n=NativeMount(channel=c);n.zero_rotator(threading.Event())
assert len(c.sent)==1 and 'SYNC_ROTATOR_ANGLE' in c.sent[0] and 'ABS_ROTATOR_ANGLE' not in c.sent[0]
c.vectors['fixture','TELESCOPE_TRACK_STATE']['values']['TRACK_ON']='On'
try:n.zero_rotator(threading.Event())
except CameraError as e:assert e.code=='mount-not-idle-or-parked'
else:raise AssertionError('zero during tracking')
assert len(c.sent)==1
print('PASS zero uses SYNC only and refuses tracking; fake INDI')

c.vectors['fixture','TELESCOPE_TRACK_STATE']['values']['TRACK_ON']='Off'
helper=Mock(return_value={'ok':True,'independentWatchdog':True,'token':'fixture'})
link=MountLink(OperationGate(),SimpleNamespace(arm=None,run=None,live=None),SimpleNamespace(arm=None,issued_owner=None),SimpleNamespace(),n,helper)
with patch('mount_link.shutting_down',return_value=False):
 try:link.command('rotator-zero',dict(requestId='fixture-zero-unarmed-00001',zeroConfirm='DEFINIR ZERO',epoch=link.control_epoch))
 except CameraError as e:assert e.code=='rotator-not-armed'
 else:raise AssertionError('zero unarmed')
 link.command('rotator-arm',dict(requestId='fixture-zero-arm-00001',rotatorConfirm='ROTACIONADOR LIVRE',epoch=link.control_epoch))
 try:link.command('rotator-zero',dict(requestId='fixture-zero-no-confirm-001',epoch=link.control_epoch))
 except CameraError as e:assert e.code=='rotator-zero-confirmation-required'
 else:raise AssertionError('zero without confirmation')
 link.command('rotator-zero',dict(requestId='fixture-zero-confirmed-001',zeroConfirm='DEFINIR ZERO',epoch=link.control_epoch))
 assert link.worker_done.wait(2) and link.error is None and not link.rotator_enabled
print('PASS zero confirmation, arming and disarm after success; no hardware')
