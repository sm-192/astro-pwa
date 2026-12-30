"""Daylight coarse/fine/verification integration, equipment completely faked."""
from pathlib import Path
import sys
import tempfile
import time
import threading
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from focus_control import FocusController
from operation_gate import OperationGate

hardware = dict(focuser='OnStep', position=500, minimum=0, maximum=10000, session=42, micronsPerStep=2, token=0, acknowledgement='Idle', moving=False,
                conflict=False, cameras=['Camera'])


class Native:
    owner = ':1.999'
    def __init__(self, **kwargs): pass
    def trains(self): return [dict(id='8', name='Focus', camera='Camera', focuser='OnStep')]
    def state(self, train): return 0
    def idle(self): pass
    def prop(self, *args): return 0
    def call(self, *args): raise AssertionError('Native HFR/start/capture should not be called in daylight')
    def close(self): pass


class Camera:
    lock = threading.RLock()
    arm = dict(owner=Native.owner, camera='Camera')
    pending = live = run = None
    frames = 0
    def command(self, action, body):
        assert action == 'start'
        gate.check('camera')
        assert body['settings']['frameType'] == 'LIGHT' and body['settings']['encoding'] == 'FITS'
        self.frames += 1
        self.run = dict(id=str(self.frames), finished=True)
        return self.run
    def snapshot(self):
        return dict(error=None, armed=bool(self.arm), ready=True, camera='Camera',
                    storage=dict(canStart=True), capabilities=dict(exposure=dict(min=.001,max=10),
                    frameTypes=['LIGHT'],encodings=[dict(id='FITS')],formats=[],iso=[]),
                    run=dict(self.run, state='Complete', latestImage='synthetic.fits') if self.run else None)


class Analysis:
    mode = 'peak'
    def analyze(self, path, roi, stars=False):
        if self.mode == 'blank': return dict(quality='inconclusive', reason='no-texture', score=None)
        value = 1000/(1+((hardware['position']-500)/10)**2) if self.mode == 'peak' else 100
        return dict(quality='measured', score=value, brightness=.3, stars=5 if stars else None, hfr=1/value if stars else None)


class Lease:
    def __init__(self, *args): pass
    def complete(self): pass
    def abandon(self): pass


with tempfile.TemporaryDirectory() as temporary, patch('operation_gate.shutting_down', return_value=False), \
     patch('focus_control.shutting_down', return_value=False), patch('threading.Event.wait', return_value=False):
    gate = OperationGate()
    camera, analysis = Camera(), Analysis()
    c = FocusController(gate, camera, None, native=Native, analysis=analysis,
                        lease=Lease, settings=Path(temporary)/'settings.json')
    c.hardware = lambda name=None: dict(hardware,stamp=time.monotonic()*1000)
    sent = []
    def send(name, group, values, kind='Switch'):
        assert gate.owner is not None, 'gate released before STOP'
        sent.append(group)
        if group == 'ASTROBERRY_FOCUS_MOVE':
            assert 460<=values['TARGET']<=540
            hardware.update(position=values['TARGET'],token=values['TOKEN'],acknowledgement='Ok')
    c.send = send
    saved = c.command('star-analyze',dict(requestId='file-only-fixture',path='star.fits',roi=.5))
    assert saved['result']['hfr'] and c.mode=='stars' and not sent and c.result['savedImage']
    config = dict(train='8', focuser='OnStep', camera='Camera', minimum=100, maximum=1000,
                  step=10, travel=40, fine=2, tolerance=5, session=42, micronsPerStep=2, expected=500)
    body = dict(requestId='daylight-workflow-fixture', roi=.5, settings=dict(camera='Camera', exposure=.01,
                formatId=None,isoIndex=None,separateFolders=True))
    with patch.object(camera,'arm',None):
        c.run('start',body,dict(config))
        assert c.error=='camera-not-armed' and not sent
    for mode, quality in [('peak', 'converged'), ('flat', 'inconclusive'), ('blank', 'inconclusive')]:
        analysis.mode = mode
        c.samples, c.error, c.job, c.active = [], None, body['requestId'], True
        hardware['position'] = 500
        camera.frames = 0
        c.mode='daylight'
        c.run('day-start', body, dict(config))
        assert not c.active and c.state == 'complete', (c.error, c.result)
        assert c.result['quality'] == quality, c.result
        assert hardware['position'] == 500
        assert camera.frames == (15 if mode == 'peak' else 9 if mode == 'flat' else 1)
        assert gate.owner is None
    c.mode='stars'
    analysis.mode='peak'
    c.samples=[]
    c.run('start', body, dict(config))
    assert c.result['quality']=='converged' and c.result['hfr'] and len(c.samples)==15
    assert [v['position'] for v in c.samples[9:14]]==[496,498,500,502,504]
    c.samples=[]
    c.run('measure', body, dict(config))
    assert c.result['quality']=='measured' and len(c.samples)==1
    with patch.object(c,'capture_day',return_value=dict(quality='measured',stars=1,hfr=2,score=.5)):
        c.samples=[]
        c.run('start',body,dict(config))
        assert c.result['reason']=='few-stars' and hardware['position']==500 and len(c.samples)==1
    for fault in ('session','cancel','position'):
        hardware.update(position=500,session=42)
        c.samples=[];c.cancel.clear();sent.clear()
        def fail(*args):
            if fault=='cancel':c.cancel.set()
            else:hardware[fault]+=1
            return dict(quality='inconclusive',reason='no-stars')
        with patch.object(c,'capture_day',side_effect=fail):
            c.run('start',body,dict(config))
        assert sent==['ASTROBERRY_FOCUS_MOVE','FOCUS_ABORT_MOTION'],sent
        assert hardware['position']!=500 and c.state in ('cancelled','error')
    c.error=None;c.cancel.clear()
    hardware.update(position=105,session=42)
    config['expected']=105
    c.run('day-start', body, config)
    assert c.error == 'focus-travel-exceeds-limits'
print('PASS: busca diurna grossa/fina, confirmacao, curva plana/sem textura, retorno e limites; zero hardware')
