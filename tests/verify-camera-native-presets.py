"""Native short shutter vs Bulb selection, fixtures only, no camera commands."""
from pathlib import Path
import runpy,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_control import CameraController,capabilities
f=runpy.run_path(str(Path(__file__).with_name('verify-camera-short-exposure.py')))
vectors=f['vectors'];vectors['CCD_EXPOSURE_PRESETS']['elements'] += [dict(name='s2',label='2'),dict(name='s30',label='30'),dict(name='over-limit',label='7200')]
assert [p['seconds'] for p in capabilities(vectors)['exposurePresets']]==[.5,.25,2,30]
with tempfile.TemporaryDirectory() as tmp:
    bus=f['Fake']();c=CameraController(root=tmp,bus=bus,definitions=lambda name:capabilities(vectors));n=0
    def request(**extra):
        global n
        n+=1;return dict(requestId='native-preset-fixture-'+str(n).zfill(16),camera=bus.camera,**extra)
    c.command('arm',request())
    for seconds in [2,30]:
        before=len(bus.writes)
        c.command('start',request(settings=dict(f['f']['settings'],exposure=seconds)))
        writes=[entry[0] for entry in bus.writes[before:]]
        assert 'restore-force-bulb' not in writes
        assert capabilities(vectors)['forceBulb'] is False
        c.snapshot();bus.state='Complete'
    assert [v[0] for v in bus.writes].count('disable-force-bulb')==1
    c.command('start',request(settings=dict(f['f']['settings'],exposure=60)))
    assert [v[0] for v in bus.writes][-5:]==['restore-force-bulb','reconnect-only-camera','restore-force-bulb','loadSequenceQueue','start']
    assert capabilities(vectors)['forceBulb'] is True
    c.snapshot();bus.state='Complete';before=len(bus.writes)
    c.command('start',request(settings=dict(f['f']['settings'],exposure=3.7)))
    assert [v[0] for v in bus.writes[before:]]==['loadSequenceQueue','start'],'Keep Bulb for non-presets'
print('PASS: advertised 2s/30s use native shutter, 60s restores Bulb with camera-only reconnect, non-presets preserved')
