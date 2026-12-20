"""Pure read-only diagnostics fixtures: no INDI, Bluetooth or hardware."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from mount_diagnostics import diagnostics
r=dict(supported=True,state='Ok')
d=diagnostics(True,True,'Meridian Limit (W) Exceeded',r,dict(East='20',West='-20'))
assert d['controllerFault']=='meridian-limit' and d['rotatorReason'] is None
assert d['meridianLimitsMinutes']==dict(East=20,West=-20)
assert d['recoveryImplemented'] and d['recoveryRequired']
assert diagnostics(False,True,None,r,{})['rotatorReason']=='disconnected'
assert diagnostics(True,False,None,r,{})['rotatorReason']=='initializing'
assert diagnostics(True,True,None,dict(supported=False,state=None),{})['rotatorReason']=='not-advertised-or-incomplete'
assert diagnostics(True,True,None,dict(supported=True,state='Alert'),{})['rotatorReason']=='driver-alert'
assert diagnostics(True,True,'Motor/Driver Fault',r,{})['controllerFault']=='controller-error'
assert diagnostics(True,True,'None',r,dict(East='nan',West='bad'))['meridianLimitsMinutes']=={}
assert diagnostics(True,True,'None',r,{})['rotatorReason'] is None
for error in ['Below Horizon Limit','Above Overhead Limit']:
    d=diagnostics(True,True,error,r,{})
    assert d['rotatorReason'] is None and d['controllerFault']=='controller-error'
    assert not d['recoveryRequired']
for error in ['Motor/Driver Fault','Limit Sense','Unspecified Error']:
    assert diagnostics(True,True,error,r,{})['rotatorReason']=='controller-error'
from unittest.mock import Mock
from mount_link import NativeMount
from camera_control import CameraError
import threading
n=NativeMount(channel=Mock())
n.read=Mock(return_value=dict(driverReady=True,connected=True,port='/dev/rfcomm0',
    parked=False,moving=False,tracking=False,coordinateState='Ok',directionSupported=True,
    trackingSupported=True,controllerError='Meridian Limit (W) Exceeded',
    rotator=dict(supported=True,state='Ok')))
n.send=Mock()
n.rates=[str(i) for i in range(10)]
for operation in [lambda:n.move('east',0),lambda:n.move('west',0),lambda:n.track()]:
    try:operation()
    except CameraError as e:assert e.code in ['onstep-controller-error','meridian-recovery-required']
    else:raise AssertionError('controller fault bypassed')
n.send.assert_not_called()
for fault in ['Below Horizon Limit','Above Overhead Limit']:
    n.read.return_value['controllerError']=fault
    try:n.move('east',3,1)
    except CameraError as e:assert e.code=='onstep-controller-error'
    else:raise AssertionError('mount geometry guard bypassed on RA')
n.read.return_value['controllerError']='Meridian Limit (W) Exceeded'
n.initiate=Mock();n.read.return_value['selectedRate']=3
for direction in ['east','west']:n.move(direction,3,1,recovery=True)
assert n.initiate.call_count==2
for direction,rate,duration in [('north',3,1),('south',3,1),('east',9,1),('east',2,1),('east',3,30)]:
    try:n.move(direction,rate,duration,recovery=True)
    except CameraError as e:assert e.code=='invalid-meridian-recovery'
    else:raise AssertionError('unbounded recovery')
n.read.return_value['controllerError']='Motor/Driver Fault'
for operation in [lambda:n.move('east',3,1,recovery=True),lambda:n.rotate(10,threading.Event())]:
    try:operation()
    except CameraError as e:assert e.code=='onstep-controller-error'
    else:raise AssertionError('hardware fault bypassed')
print('PASS diagnostics and explicit bounded RA recovery; tracking/hardware faults blocked; no hardware')
