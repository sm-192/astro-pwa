"""Stellar and daylight measurements on image files, without equipment commands."""
import math
import os
from pathlib import Path
import threading
from capture_files import FileError


def sharpness(pixels, white=None):
    import numpy as np
    a = np.asarray(pixels, dtype=np.float32)
    if a.ndim != 2 or min(a.shape) < 64 or not np.isfinite(a).all():
        return dict(quality='inconclusive', reason='invalid-image', score=None)
    if white is None or not math.isfinite(white) or white <= 0:
        return dict(quality='inconclusive', reason='unknown-range', score=None)
    with np.errstate(over='ignore', invalid='ignore'):
        a = a/white
    if not np.isfinite(a).all():
        return dict(quality='inconclusive', reason='invalid-image', score=None)
    saturation = float(np.mean(a >= .995))
    dark = float(np.mean(a <= .005))
    brightness = float(np.mean(a))
    low, high = map(float, np.percentile(a, [5, 95]))
    if saturation > .03 or dark > .9:
        return dict(quality='inconclusive', reason='exposure', score=None,
                    saturation=saturation, brightness=brightness)
    if high-low < .025:
        return dict(quality='inconclusive', reason='no-texture', score=None,
                    saturation=saturation, brightness=brightness)
    # Gaussian smoothing suppresses read noise and single-pixel hot pixels.
    def smooth(v):
        v = np.pad(v, ((0, 0), (2, 2)), mode='reflect')
        v = (v[:, :-4]+4*v[:, 1:-3]+6*v[:, 2:-2]+4*v[:, 3:-1]+v[:, 4:])/16
        v = np.pad(v, ((2, 2), (0, 0)), mode='reflect')
        return (v[:-4]+4*v[1:-3]+6*v[2:-2]+4*v[3:-1]+v[4:])/16
    a = smooth(a)
    gy, gx = np.gradient(a)
    energy = gx*gx+gy*gy
    # Require repeatable detail in several portions of the selected area.
    tiles = [float(np.mean(t)) for rows in np.array_split(energy, 3)
             for t in np.array_split(rows, 3, axis=1)]
    textured = sum(v > 1e-6 for v in tiles)
    score = float(np.mean(energy))*1000000
    if not math.isfinite(score):
        return dict(quality='inconclusive', reason='invalid-image', score=None)
    if textured < 3 or score < 1:
        return dict(quality='inconclusive', reason='no-texture', score=None,
                    saturation=saturation, brightness=brightness)
    return dict(quality='measured', reason=None, score=score, brightness=brightness,
                saturation=saturation, texturedTiles=textured)


def stellar_hfr(pixels, white):
    """Median half-flux radius of isolated, unsaturated stellar profiles."""
    import numpy as np
    from scipy.ndimage import gaussian_filter, maximum_filter
    a = np.asarray(pixels, dtype=np.float32)
    def reject(reason):
        return dict(quality='inconclusive', reason=reason, score=None, hfr=None)
    if a.ndim!=2 or min(a.shape)<64 or not np.isfinite(a).all():
        return reject('invalid-image')
    if white is None or not math.isfinite(white) or white<=0:
        return reject('unknown-range')
    if np.mean(a>=.995*white)>.001:
        return reject('exposure')
    background = float(np.median(a))
    noise = max(float(np.median(np.abs(a-background)))*1.4826, white/65536)
    smooth = gaussian_filter(a, 1)
    peaks = (smooth > background+8*noise) & (smooth == maximum_filter(smooth,size=23))
    ys,xs = np.nonzero(peaks)
    if not len(xs) or len(xs)>10000:
        return reject('no-stars')
    stars = []
    saturated = False
    y,x = np.mgrid[-10:11,-10:11]
    ring = x*x+y*y>=81
    for i in np.argsort(smooth[ys,xs])[-100:][::-1]:
        cy,cx = int(ys[i]),int(xs[i])
        p = a[cy-10:cy+11,cx-10:cx+11]
        if p.shape!=(21,21):
            continue
        if p.max()>=.985*white:
            saturated = True
            continue
        sky = np.median(p[ring])
        flux = np.where(~ring & (p>sky+2*noise),p-sky,0)
        total = float(flux.sum())
        if total<=0 or flux.max()>.6*total or np.count_nonzero(flux)<7:
            continue
        dx,dy = float((x*flux).sum()/total),float((y*flux).sum()/total)
        if dx*dx+dy*dy>4:
            continue
        r = np.hypot(x-dx,y-dy).ravel()
        order = r.argsort()
        cumulative = np.cumsum(flux.ravel()[order])
        radius = float(np.interp(total/2,cumulative,r[order]))
        if .65<radius<5 and flux.ravel()[r>7].sum()<.12*total:
            # Interpolate both half-height crossings along each axis at the peak.
            iy,ix = np.unravel_index(p.argmax(), p.shape)
            if abs(ix-10)>2 or abs(iy-10)>2:
                continue
            half = (float(p[iy,ix])+float(sky))/2
            def crossing(ray):
                for j in range(1,len(ray)):
                    if ray[j] <= half:
                        return j-1+(ray[j-1]-half)/(ray[j-1]-ray[j])
                return math.nan
            wx = crossing(p[iy,ix:])+crossing(p[iy,ix::-1])
            wy = crossing(p[iy:,ix])+crossing(p[iy::-1,ix])
            if not (1.2<wx<12 and 1.2<wy<12 and max(wx,wy)<1.8*min(wx,wy)):
                continue
            stars.append((cx,cy,radius,total,math.sqrt(wx*wy)))
        if len(stars)>=24:
            break
    if not stars:
        return reject('star-saturated' if saturated else 'no-stars')
    hfr = float(np.median([v[2] for v in stars]))
    return dict(quality='measured', score=1/hfr, hfr=hfr, stars=len(stars),
                fwhm=float(np.median([v[4] for v in stars])),
                centers=[[v[0],v[1]] for v in stars],
                brightness=float(np.median([v[3] for v in stars]))/white)


def comparable(a,b):
    if a.get('dimensions')!=b.get('dimensions') or a.get('metric')!=b.get('metric'):
        return False
    low,high = sorted([a.get('brightness',0),b.get('brightness',0)])
    if not 0 < low <= high <= 1.15*low:
        return False
    if 'centers' in a:
        # Reject a different field or a large change in the detectable population.
        first,other = a['centers'], b.get('centers',[])
        matches = sum(any(math.hypot(x-u,y-v)<=5 for u,v in other) for x,y in first)
        return matches>=max(3,.8*max(len(first),len(other)))
    return True


def select_best(samples):
    """A peak must be bracketed, prominent, and confirmed by a separate exposure."""
    usable = [s for s in samples if s.get('score') is not None and s.get('quality') == 'measured']
    if len(usable) != len(samples) or len(usable) < 5:
        return dict(quality='inconclusive', reason='insufficient-samples')
    usable = sorted(usable, key=lambda s: s['position'])
    shapes = {tuple(s['dimensions']) for s in usable if s.get('dimensions')}
    if len(shapes) > 1:
        return dict(quality='inconclusive', reason='image-scale-changed')
    if len({s['position'] for s in usable}) != len(usable):
        return dict(quality='inconclusive', reason='duplicate-position')
    brightness = [s.get('brightness', 0) for s in usable]
    if min(brightness) <= 0 or max(brightness)/min(brightness) > 1.15:
        return dict(quality='inconclusive', reason='exposure-changed')
    if max(s['score'] for s in usable) < 1.05*min(s['score'] for s in usable):
        return dict(quality='inconclusive', reason='flat-curve')
    best = max(range(len(usable)), key=lambda i: usable[i]['score'])
    if best in [0, len(usable)-1]:
        return dict(quality='inconclusive', reason='peak-outside-range')
    peak = usable[best]
    # At least 5% separation from both ends: a flat/noisy series is not focus.
    if peak['score'] < 1.05*max(usable[0]['score'], usable[-1]['score']):
        return dict(quality='inconclusive', reason='flat-curve')
    return dict(quality='candidate', position=peak['position'], score=peak['score'])


class DaylightAnalysis:
    def __init__(self, files, completed=lambda path: False):
        self.files, self.completed = files, completed
        self.lock = threading.Lock()

    def analyze(self, path, roi=.5, stars=False):
        if type(roi) not in [int, float] or roi not in [.25, .5, .8]:
            raise FileError('invalid-focus-roi')
        if not self.lock.acquire(blocking=False):
            raise FileError('focus-analysis-busy', 429)
        try:
            with self.files.open_file(path, allow_completed=self.completed(path)) as source:
                if os.fstat(source.fileno()).st_size > 512*1024*1024:
                    raise FileError('image-too-large', 413)
                try:
                    pixels, white, dimensions = self.decode(source, Path(path).suffix.lower(), roi, stars)
                    result = stellar_hfr(pixels, white) if stars else sharpness(pixels, white)
                except FileError:
                    raise
                except Exception:
                    raise FileError('image-decode-failed', 422) from None
                return dict(result, roi=roi, dimensions=dimensions, path=path,
                            metric='hfr' if stars else 'smoothed-gradient-energy', source='pi-stars' if stars else 'pi-daylight', simulated=False)
        finally:
            self.lock.release()

    @staticmethod
    def decode(source, extension, roi, stars=False):
        import numpy as np
        def crop(a):
            if a.ndim != 2 or min(a.shape) < 64 or a.size > 64*1024*1024:
                raise FileError('image-shape-unsupported', 422)
            h, w = a.shape
            rh, rw = max(64, int(h*roi)), max(64, int(w*roi))
            return a[(h-rh)//2:(h+rh)//2, (w-rw)//2:(w+rw)//2].astype(np.float32), [w, h]
        def reduce(a):
            block = max(1, math.ceil(max(a.shape)/1024))
            h, w = a.shape[0]//block*block, a.shape[1]//block*block
            return a[:h, :w].reshape(h//block, block, w//block, block).mean(axis=(1, 3))
        def cfa(a, white):
            h, w = a.shape[0]//2*2, a.shape[1]//2*2
            cells = a[:h, :w].reshape(h//2, 2, w//2, 2)
            result = cells.mean(axis=(1, 3))
            # Averaging can otherwise hide a clipped channel in a stellar core.
            if stars and white is not None:
                result[cells.max(axis=(1, 3))>=.985*white] = white
            return result
        if extension in ['.fit', '.fits', '.fts']:
            from astropy.io import fits
            with fits.open(source, memmap=True, do_not_scale_image_data=True) as hdus:
                hdu = next((h for h in hdus if h.header.get('NAXIS') == 2), None)
                if hdu is None:
                    raise FileError('image-shape-unsupported', 422)
                a, dimensions = crop(hdu.data)
                scale, zero = float(hdu.header.get('BSCALE', 1)), float(hdu.header.get('BZERO', 0))
                a = a*scale+zero
                bitpix = int(hdu.header.get('BITPIX', 0))
                white = hdu.header.get('SATURATE')
                if white is None:
                    white = 255 if bitpix == 8 else (2**(bitpix-1)-1)*scale+zero if bitpix in [16, 32] else None
                # Average CFA cells; do not reward Bayer pattern contrast as scene detail.
                if hdu.header.get('BAYERPAT') in ['RGGB', 'BGGR', 'GRBG', 'GBRG']:
                    a = cfa(a, white)
                # Stellar HFR is in analysis pixels (one per 2x2 cell for CFA).
                return (a if stars else reduce(a)), float(white) if white is not None else None, dimensions
        if extension in ['.cr2', '.cr3', '.nef', '.arw', '.dng', '.raf', '.orf', '.rw2', '.pef', '.raw']:
            import rawpy
            with rawpy.imread(source) as raw:
                a, dimensions = crop(raw.raw_image_visible)
                black = float(np.mean(raw.black_level_per_channel))
                a = np.maximum(0, a-black)
                a = cfa(a, float(raw.white_level)-black)
                return (a if stars else reduce(a)), float(raw.white_level)-black, dimensions
        if extension in ['.jpg', '.jpeg', '.png']:
            from PIL import Image
            with Image.open(source) as image:
                if image.width*image.height > 64*1024*1024:
                    raise FileError('image-too-large', 413)
                a, dimensions = crop(np.asarray(image.convert('L')))
                return reduce(a), 255., dimensions
        raise FileError('image-format-unsupported', 415)
