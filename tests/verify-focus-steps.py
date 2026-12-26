"""Readback and image fixtures. No ports, D-Bus, camera or controller."""
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch, MagicMock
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
    # A verified Mid is a change of coordinates, never physical travel.
    original=ch.inventory
    version='10.30h'
    def enabled(**kwargs):
        vectors=original()
        for prop,values in [('Firmware Info',dict(Number=version)),
                            ('Foc1Rate',dict(Focus1_2='Off',Focus1_0='Off')),
                            ('Compensation T°',dict(Off='On')),('TELESCOPE_TRACK_STATE',dict(TRACK_ON='Off'))]:
            vectors['OnStep',prop]=dict(values=values,state='Ok')
        return vectors
    with patch.object(ch,'inventory',side_effect=enabled):
        for version in ('10.30e','10.30f','10.30h','11.02x',''):
            assert c.hardware()['autoCenter']
        with patch.object(c,'native',side_effect=CameraError('ekos-not-ready')):
            snapshot=c.snapshot()
            assert snapshot['hardware']['position']==49 and not snapshot['hardware']['canCenter']
            assert snapshot['trainError']=='ekos-not-ready' and not snapshot['connectionError']
            assert not snapshot['trains'] and not ch.messages
        for prop,key,value in [('Foc1Rate','Focus1_2','On'),('Compensation T°','Off','Off'),
                               ('TELESCOPE_TRACK_STATE','TRACK_ON','On')]:
            bad=enabled()
            bad['OnStep',prop]['values'][key]=value
            with patch.object(ch,'inventory',return_value=bad):
                assert not c.hardware()['canCenter']
        bad=enabled()
        del bad['OnStep','FOCUS_ABORT_MOTION']
        with patch.object(ch,'inventory',return_value=bad):
            fails(c.hardware,'focus-resolution-unavailable')
        with patch.object(c,'config',dict(minimum=5,maximum=25000)):
            assert not c.hardware()['autoCenter']
        for origin,sign in [(9,-1),(25000,1)]:
            ch.steps['POSITION']=origin
            before=c.hardware()
            config=dict(focuser='OnStep',session=123,expected=origin,micronsPerStep=2,minimum=0,maximum=25000)
            def reset(*args,**kwargs):
                ch.steps.update(POSITION=12500,STAMP=int(time.monotonic()*1000)+30)
                assert c.hardware()['relative']==before['relative']
            with patch.object(ch,'send',side_effect=reset):
                c.recenter(config,before,automatic=True)
            assert c.hardware()['relative']==before['relative'] and config['expected']==12500
            ch.steps['POSITION']+=sign
            assert c.hardware()['relative']==before['relative']+sign
    # Missing Ekos Focus module after a DSLR startup failure. Exercise the
    # real request worker with an in-memory channel and no hardware lease.
    import threading
    from types import SimpleNamespace
    vectors=enabled()
    for p,v in [('ASTROBERRY_POLLING',dict(STATE='ready')),
                ('TELESCOPE_MOTION_NS',dict(MOTION_NORTH='Off',MOTION_SOUTH='Off')),
                ('TELESCOPE_MOTION_WE',dict(MOTION_WEST='Off',MOTION_EAST='Off')),
                ('TELESCOPE_HOME',{}),('TELESCOPE_PARK',{}),('EQUATORIAL_EOD_COORD',{})]:
        vectors['OnStep',p]=dict(values=v,state='Ok')
    cam=SimpleNamespace(lock=threading.Lock(),live=None,pending=None,run=None)
    dbus=MagicMock()
    status=dict(ekosStatus=3,status=0)
    dbus.SessionBus.return_value.get_object.return_value.Get.side_effect=lambda _,k,**kw:status[k]
    direct=FocusController(OperationGate(),cam,ch,native=MagicMock(side_effect=CameraError('ekos-not-ready')),
                           lease=MagicMock(),settings=Path(tmp)/'direct.json')
    ch.steps.update(POSITION=500,STAMP=int(time.monotonic()*1000))
    with patch.dict(sys.modules,{'dbus':dbus}),patch.object(ch,'inventory',return_value=vectors),patch.object(direct,'wait_target'):
        assert direct.snapshot()['hardware']['directManual']
        for k,v in [('ekosStatus',1),('ekosStatus',2),('status',1)]:
            with patch.dict(status,{k:v}):
                assert not direct.snapshot()['hardware'].get('directManual')
        for p in ['TELESCOPE_HOME','TELESCOPE_MOTION_NS','TELESCOPE_TRACK_STATE']:
            with patch.dict(vectors['OnStep',p],state='Busy'):
                assert not direct.snapshot()['hardware'].get('directManual')
        with patch.object(cam,'pending',True):
            assert not direct.snapshot()['hardware'].get('directManual')
        direct.native.reset_mock()
        for direction,target in [('in',490),('out',510)]:
            direct.command('nudge',dict(requestId='direct-test-focus-'+direction,session=123,steps=10,direction=direction))
            for _ in range(200):
                if not direct.active:break
                time.sleep(.005)
            assert direct.state=='complete',direct.error
            assert len(ch.messages)==1 and 'name="TARGET">'+str(target)+'<' in ch.messages.pop()
        direct.native.assert_not_called()
    ch.steps.update(POSITION=49,UM_PER_STEP=.125,SESSION=124)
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
    with patch.dict(ch.steps,{'POSITION':50}):
        fails(lambda:c.wait_target(config,50,ch.token),'focus-ack-conflict')
    assert len(ch.messages)==1, 'No retry after a conflicting acknowledgement'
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
