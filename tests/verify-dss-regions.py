"""Geometry and package validation; no network and no hardware."""
import importlib.util, math
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dss', root/'tools/build-dss-regions.py')
dss = importlib.util.module_from_spec(spec); spec.loader.exec_module(dss)
for pix in range(12):
    v = dss.vector(0, pix)
    assert abs(sum(x*x for x in v)-1) < 1e-12
    assert abs(v[2] - (2/3 if pix < 4 else 0 if pix < 8 else -2/3)) < 1e-12
areas = dss.regions(root)
selected = set(dss.selection(areas))
assert len(areas) == 13 and 1000 < len(selected) < 15000
for order, pix in selected:
    assert 4 <= order <= 7 and 0 <= pix < 12*4**order
    if order > 4:
        assert (order-1, pix//4) in selected
# Each requested centre is covered, including negative declinations and RA wrap.
for region in areas:
    near = [sum(a*b for a,b in zip(dss.vector(7,pix),region['vector']))
            for order,pix in selected if order == 7]
    assert max(near) > math.cos(math.radians(.5)), region['name']
assert not dss.valid_webp(b'<html>404</html>')
assert not dss.valid_webp(b'RIFF\x00\x00\x00\x00WEBPinvalid')
print('PASS: HEALPix centres, 13 regions, parent hierarchy, coverage and invalid image rejection')
