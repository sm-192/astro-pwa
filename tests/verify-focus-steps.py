"""Readback and image fixtures. No ports, D-Bus, camera or controller."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from focus_control import CameraError, FocusController
from focus_daylight import stellar_hfr, comparable
from operation_gate import OperationGate


class Channel:
    def __init__(self):
        self.steps = dict(POSITION=100, MINIMUM=0, MAXIMUM=25000, UM_PER_STEP=2,
                          RATE=3, SESSION=123, STAMP=int(time.monotonic()*1000))
        self.messages = []
        self.ack = 'Idle'
        self.token = 0

    def inventory(self, **kwargs):
        groups = dict(DRIVER_INFO=dict(DRIVER_EXEC='indi_lx200_OnStep'), CONNECTION=dict(CONNECT='On'),
                      ABS_FOCUS_POSITION=dict(FOCUS_ABSOLUTE_POSITION=200), FOCUS_ABORT_MOTION=dict(ABORT='Off'),
                      ASTROBERRY_FOCUS=self.steps, ASTROBERRY_FOCUS_MOVE=dict(TOKEN=self.token))
        return {('OnStep', p):dict(values=v,state=self.ack if p=='ASTROBERRY_FOCUS_MOVE' else 'Ok')
                for p,v in groups.items()}

    def send(self, xml, **kwargs):
        self.messages.append(xml)


def fails(fn, code):
    try:
        fn()
        raise AssertionError('accepted '+code)
    except CameraError as exc:
        assert exc.code==code, exc.code


with tempfile.TemporaryDirectory() as tmp, patch('operation_gate.shutting_down', return_value=False), \
     patch('focus_control.shutting_down', return_value=False):
    ch=Channel()
    c=FocusController(OperationGate(),None,ch,settings=Path(tmp)/'fixture.json')
    assert c.hardware()['relative']==0 and c.hardware()['position']==100
    ch.steps['POSITION']=200
    assert c.hardware()['relative']==100
    ch.steps['POSITION']=50
    assert c.hardware()['relative']==-50
    zero=dict(requestId='focus-test-zero-0001',session=123)
    c.command('zero',zero)
    assert c.hardware()['relative']==0 and c.hardware()['position']==50 and not ch.messages
    state=dict(c.hardware(),canCenter=True)
    for field in ['moving','conflict']:
        fails(lambda:c.check_center(dict(state,**{field:True}),None),'focus-center-unavailable')
    fails(lambda:c.check_center(c.hardware(),None),'focus-center-unavailable')
    fails(lambda:c.check_center(state,dict(minimum=20,maximum=24000)),'focus-custom-limits')
    fails(lambda:c.check_center(dict(state,position=12500),None),'focus-center-unavailable')
    c.check_center(dict(state,position=24999),None)
    ch.steps['POSITION']=49
    c.command('zero',zero)
    assert c.hardware()['relative']==-1
    for key,invalid in [('UM_PER_STEP',0),('UM_PER_STEP',float('nan')),('UM_PER_STEP',float('inf')),
                        ('POSITION',5.5),('MAXIMUM',20),('STAMP',1),('RATE',0)]:
        with patch.dict(ch.steps,{key:invalid}):
            fails(c.hardware,'focus-resolution-unavailable')
    ch.steps.update(UM_PER_STEP=.125,SESSION=124)
    assert c.hardware()['relative']==0
    fails(lambda:c.command('zero',dict(zero,requestId='focus-test-zero-0002')),'focus-ownership-lost')
    config=dict(focuser='OnStep',session=124,expected=49,micronsPerStep=.125,minimum=0,maximum=25000)
    fails(lambda:c.dispatch(config,c.hardware(),350),'focus-limit-exceeded')
    fails(lambda:c.dispatch(config,c.hardware(),-1),'focus-limit-exceeded')
    assert not ch.messages
    ch.token=c.dispatch(config,c.hardware(),50)
    assert 'name="TARGET">50<' in ch.messages[-1] and 'ABS_FOCUS_POSITION' not in ch.messages[-1]
    ch.ack='Alert'
    fails(lambda:c.wait_target(config,50,ch.token),'focus-command-rejected')
    ch.steps['SESSION']=125
    fails(lambda:c.wait_target(config,50,ch.token),'focus-ownership-lost')

y,x=np.mgrid[:256,:256]
def stars(width, offset=0):
    a=np.full((256,256),1000.)
    for cy,cx in [(51,40),(80,185),(170,60),(200,193),(120,125)]:
        a+=55000/width**2*np.exp(-((x-cx-offset)**2+(y-cy)**2)/(2*width**2))
    return stellar_hfr(a,65535)

a,b=stars(1.5),stars(2.6)
assert a['hfr']<b['hfr'] and a['score']>b['score'] and comparable(a,b)
assert not comparable(a,stars(1.5,12))
for frame in [np.ones((128,128)),np.full((128,128),65535),np.full((128,128),np.nan)]:
    assert stellar_hfr(frame,65535)['quality']=='inconclusive'
print('PASS: native units, relative zero, negative, stale, rejection, reconnect, HFR, blank and saturated')
