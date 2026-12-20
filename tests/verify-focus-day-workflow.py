"""Daylight coarse/fine/verification integration, equipment completely faked."""
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from focus_control import FocusController
from operation_gate import OperationGate

hardware = dict(focuser='OnStep', position=500, maximum=10000, moving=False,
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
        return dict(error=None, run=dict(self.run, state='Complete', latestImage='synthetic.fits'))


class Analysis:
    mode = 'peak'
    def analyze(self, path, roi):
        if self.mode == 'blank': return dict(quality='inconclusive', reason='no-texture', score=None)
        value = 1000/(1+((hardware['position']-500)/10)**2) if self.mode == 'peak' else 100
        return dict(quality='measured', score=value, brightness=.3)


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
    c.hardware = lambda name=None: dict(hardware)
    sent = []
    def send(name, group, values, kind='Switch'):
        assert gate.owner is not None, 'gate released before STOP'
        sent.append(group)
        if group == 'ABS_FOCUS_POSITION': hardware['position'] = values['FOCUS_ABSOLUTE_POSITION']
    c.send = send
    config = dict(train='8', focuser='OnStep', camera='Camera', minimum=100, maximum=1000,
                  step=10, travel=100, tolerance=5)
    body = dict(requestId='daylight-workflow-fixture', roi=.5, settings=dict(camera='Camera', exposure=.01))
    for mode, quality in [('peak', 'converged'), ('flat', 'inconclusive'), ('blank', 'inconclusive')]:
        analysis.mode = mode
        c.samples, c.error, c.job, c.active = [], None, body['requestId'], True
        hardware['position'] = 500
        camera.frames = 0
        c.run('day-start', body, config)
        assert not c.active and c.state == 'complete', (c.error, c.result)
        assert c.result['quality'] == quality, c.result
        assert hardware['position'] == 500
        assert camera.frames == (15 if mode == 'peak' else 9 if mode == 'flat' else 1)
        assert gate.owner is None
    c.error = None
    hardware['position'] = 105
    c.run('day-start', body, config)
    assert c.error == 'focus-travel-exceeds-limits'
print('PASS: busca diurna grossa/fina, confirmacao, curva plana/sem textura, retorno e limites; zero hardware')
