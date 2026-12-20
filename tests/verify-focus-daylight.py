"""Synthetic daylight scenes; no camera, focuser, D-Bus or network access."""
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
import numpy as np
from PIL import Image, ImageFilter
from astropy.io import fits
from focus_daylight import sharpness, select_best, DaylightAnalysis
from capture_files import CaptureFiles, FileError

y, x = np.mgrid[:512, :512]
scene = (40+150*((x//12+y//13)%2)+20*np.sin(x/18)).astype('uint8')
scores = []
for radius in [5, 3, 0, 3, 5]:
    image = Image.fromarray(scene).filter(ImageFilter.GaussianBlur(radius))
    result = sharpness(np.asarray(image), 255)
    assert result['quality'] == 'measured', result
    scores.append(result)
assert scores[2]['score'] > scores[1]['score'] > scores[0]['score']
samples = [dict(s, position=i*10) for i, s in enumerate(scores)]
assert select_best(samples)['position'] == 20
assert select_best(samples)['quality'] == 'candidate'
flat = [dict(s, score=10) for s in samples]
assert select_best(flat)['reason'] == 'flat-curve'
edge = [dict(s, score=10+i*5) for i, s in enumerate(samples)]
assert select_best(edge)['reason'] == 'peak-outside-range'
changed = [dict(s) for s in samples]; changed[0]['brightness'] *= .5
assert select_best(changed)['reason'] == 'exposure-changed'
for value in [np.zeros((512, 512)), np.ones((512, 512))*255, np.ones((512, 512))*100]:
    assert sharpness(value, 255)['quality'] == 'inconclusive'
assert sharpness(np.full((128, 128), float('nan')), 255)['quality'] == 'inconclusive'
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    fits.writeto(root/'scene.fits', scene.astype('uint16')*200)
    Image.fromarray(scene).save(root/'scene.png')
    files = CaptureFiles(root)
    analysis = DaylightAnalysis(files)
    for name in ['scene.fits', 'scene.png']:
        value = analysis.analyze(name)
        assert value['quality'] == 'measured' and value['dimensions'] == [512, 512]
        assert value['simulated'] is False  # Pixels are measured, source fixture is synthetic.
    for name in ['../scene.fits', '/etc/passwd', 'missing.fits']:
        try:
            analysis.analyze(name)
            raise AssertionError(name)
        except FileError:
            pass
    try:
        analysis.analyze('scene.fits', .99)
        raise AssertionError('ROI accepted')
    except FileError:
        pass
print('PASS: nitidez diurna; blur ordenado, pico delimitado, exposicao/textura, FITS/PNG e caminhos seguros')
