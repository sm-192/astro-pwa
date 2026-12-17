"""Pure read-only diagnostics fixtures: no INDI, Bluetooth or hardware."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from mount_diagnostics import diagnostics
r=dict(supported=True,state='Ok')
d=diagnostics(True,True,'Meridian Limit (W) Exceeded',r,dict(East='20',West='-20'))
assert d['controllerFault']==d['rotatorReason']=='meridian-limit'
assert d['meridianLimitsMinutes']==dict(East=20,West=-20)
assert not d['recoveryImplemented']
assert diagnostics(False,True,None,r,{})['rotatorReason']=='disconnected'
assert diagnostics(True,False,None,r,{})['rotatorReason']=='initializing'
assert diagnostics(True,True,None,dict(supported=False,state=None),{})['rotatorReason']=='not-advertised-or-incomplete'
assert diagnostics(True,True,None,dict(supported=True,state='Alert'),{})['rotatorReason']=='driver-alert'
assert diagnostics(True,True,'Motor/Driver Fault',r,{})['controllerFault']=='controller-error'
assert diagnostics(True,True,'None',r,dict(East='nan',West='bad'))['meridianLimitsMinutes']=={}
assert diagnostics(True,True,'None',r,{})['rotatorReason'] is None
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
for operation in [lambda:n.move('east',0),lambda:n.move('west',0),lambda:n.track(),lambda:n.rotate(10,threading.Event())]:
    try:operation()
    except CameraError as e:assert e.code=='onstep-controller-error'
    else:raise AssertionError('controller fault bypassed')
n.send.assert_not_called()
print('PASS read-only mount diagnostics: limits, shared fault, disconnected/initializing/missing rotator; no authorization changes')
