"""Prepare regional DSS HiPS textures on the Pi; never run from the PWA.

No dependencies. Nested HEALPix centres follow the matching Stellarium
src/algos/healpix.c; conservative bounds include border tiles and parents.
Existing files are retained. Publication is a separate, verified operation.
"""
from pathlib import Path
import argparse, concurrent.futures, hashlib, json, math, re, threading, time
import urllib.request

BASE = 'https://stellarium.sfo2.cdn.digitaloceanspaces.com/surveys/dss/v1/'
FACES = [(1, 0), (3, 0), (5, 0), (7, 0), (0, -1), (2, -1),
         (4, -1), (6, -1), (1, -2), (3, -2), (5, -2), (7, -2)]
REGIONS = [('M 42', 4), ('IC 4604', 7), ('NGC 3372', 4), ('M 8', 3),
           ('M 16', 3), ('M 17', 3), ('NGC 7000', 4),
           ('NGC 2244', 3), ('M 31', 4), ('M 33', 3), ('LMC', 6),
           ('SMC', 4), ('NGC 1499', 3)]


def vector(order, pix):
    n = 1 << order
    face, bits = divmod(pix, n * n)
    ix = sum(((bits >> (2 * k)) & 1) << k for k in range(order))
    iy = sum(((bits >> (2 * k + 1)) & 1) << k for k in range(order))
    x = (FACES[face][0] + (ix - iy) / n) * math.pi / 4
    y = (FACES[face][1] + (ix + iy + 1) / n) * math.pi / 4
    if abs(y) > math.pi / 4:
        sigma = 2 - abs(y * 4) / math.pi
        z = (1 if y > 0 else -1) * (1 - sigma * sigma / 3)
        xc = -math.pi + (2 * math.floor((x + math.pi) * 2 / math.pi) + 1) * math.pi / 4
        phi = xc + (x - xc) / sigma if sigma else x
    else:
        phi, z = x, y * 8 / (math.pi * 3)
    st = math.sqrt(max(0, 1 - z * z))
    return st * math.cos(phi), st * math.sin(phi), z


def regions(root):
    text = (root / 'frontend/data/atlas-catalog.js').read_text(encoding='utf-8')
    objects = json.loads(text.split('const data=', 1)[1].split(';root.', 1)[0])['objects']
    result = []
    for name, radius in REGIONS:
        obj = next(o for o in objects if name in [o['designation'], o['id'], *o['aliases']])
        ra, dec = math.radians(obj['ra'] * 15), math.radians(obj['dec'])
        result.append(dict(name=name, ra=obj['ra'], dec=obj['dec'], radius=radius,
                           vector=[math.cos(dec)*math.cos(ra), math.cos(dec)*math.sin(ra), math.sin(dec)]))
    return result


def selection(areas, max_order=7):
    selected = set()
    def visit(order, pix):
        v = vector(order, pix)
        # 2.5/nside radians deliberately exceeds the HEALPix cell radius.
        if not any(sum(a*b for a, b in zip(v, r['vector'])) >=
                   math.cos(min(math.pi, math.radians(r['radius']) + 2.5/(1 << order))) for r in areas):
            return
        if order >= 4:
            selected.add((order, pix))
        if order < max_order:
            for child in range(4):
                visit(order + 1, pix * 4 + child)
    for pix in range(12):
        visit(0, pix)
    return sorted(selected)


def relative(order, pix):
    return f'Norder{order}/Dir{pix//10000*10000}/Npix{pix}.webp'


def valid_webp(data):
    return len(data) > 20 and data[:4] == b'RIFF' and data[8:12] == b'WEBP' and int.from_bytes(data[4:8], 'little') + 8 == len(data)


def verify(stage):
    manifest = json.loads((stage / 'manifest.json').read_text())
    expected = selection(manifest['regions'], manifest['maxOrder'])
    assert {x['path'] for x in manifest['files']} == {relative(*x) for x in expected}
    for row in manifest['files']:
        data = (stage / row['path']).read_bytes()
        assert valid_webp(data) and len(data) == row['bytes']
        assert hashlib.sha256(data).hexdigest() == row['sha256'], row['path']
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', required=True, type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.verify:
        manifest = verify(args.stage)
        print('VERIFIED', len(manifest['files']), 'tiles', flush=True)
        return
    root = Path(__file__).resolve().parents[1]
    areas = regions(root); jobs = selection(areas)
    print('PLAN', len(areas), 'regions,', len(jobs), 'tiles, orders 4-7', flush=True)
    if args.plan:
        return
    stage = args.stage.resolve(); stage.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock(); total = 0
    def download(job):
        nonlocal total
        rel = relative(*job); dest = stage / rel
        for attempt in range(4):
            try:
                if dest.exists():
                    data = dest.read_bytes()
                else:
                    with urllib.request.urlopen(BASE + rel, timeout=40) as response:
                        data = response.read(2*1024*1024 + 1)
                assert len(data) <= 2*1024*1024 and valid_webp(data), rel
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(attempt + 1)
        with lock:
            total += len(data)
            assert total <= 768*1024*1024, 'Download budget exceeded'
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            temp = dest.with_suffix('.partial'); temp.write_bytes(data); temp.replace(dest)
        return dict(path=rel, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), url=BASE+rel)
    files = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        for i, entry in enumerate(pool.map(download, jobs), 1):
            files.append(entry)
            if i % 100 == 0:
                print('DOWNLOADED', i, '/', len(jobs), round(total/1048576, 1), 'MiB', flush=True)
    manifest = dict(version=1, source=BASE, maxOrder=7, tileWidth=512,
                    nominalArcsecPerPixel=math.degrees(math.sqrt(math.pi/3)/(128*512))*3600,
                    regions=areas, files=files, totalBytes=sum(f['bytes'] for f in files),
                    credits='DSS STScI/NASA; colored and HEALPix by CDS CNRS/Unistra. Original survey acknowledgements retained.')
    (stage/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    verify(stage)
    (stage/'READY.json').write_text(json.dumps(dict(complete=True, maxOrder=7, regions=len(areas), tiles=len(files), totalBytes=manifest['totalBytes'])))
    print('COMPLETE', len(files), round(manifest['totalBytes']/1048576, 2), 'MiB', flush=True)


if __name__ == '__main__':
    main()
