"""Live freshness depends on monotonic age, never Pi/browser UTC agreement."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from camera_live import LiveReceiver
r=LiveReceiver('Fake camera');r.active=True
with patch('camera_live.time.monotonic',return_value=100):
    for stamp in [1,9999999999999]:
        r.latest=(1,stamp,b'jpeg',99.97)
        with patch('camera_live.time.time',return_value=-999999999):
            assert r.frame()==(1,stamp,b'jpeg')
            assert abs(r.status()['frameAgeMs']-30)<.001
    r.latest=(2,100000,b'jpeg',94)
    assert r.frame() is None and r.status()['frameAgeMs']==6000
    r.latest=(3,100000,b'jpeg')
    assert r.frame() is None and r.status()['frameAgeMs'] is None
    r.latest=None
    assert r.frame() is None and r.status()['frameAgeMs'] is None
print('PASS: live monotonic freshness, UTC jumps/future/past, stale frames rejected; no hardware')
