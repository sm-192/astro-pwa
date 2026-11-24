"""Real saved-image previews. Originals remain untouched; no camera calls."""
from pathlib import Path
from collections import OrderedDict
import io,math,os,threading
from capture_files import FileError


class ImagePreview:
    def __init__(self,files,completed=lambda path:False):
        self.files,self.completed=files,completed
        self.lock=threading.Lock()
        self.cache=OrderedDict()

    def render(self,path,stretch='auto'):
        if stretch not in ['auto','linear']:raise FileError('invalid-stretch')
        with self.lock,self.files.open_file(path,allow_completed=self.completed(path)) as source:
            info=os.fstat(source.fileno())
            if info.st_size>512*1024*1024:raise FileError('image-too-large',413)
            key=(path,info.st_size,info.st_mtime_ns,stretch)
            if key in self.cache:return self.cache[key]
            try:result=self.decode(source,Path(path).suffix.lower(),stretch)
            except FileError:raise
            except Exception:raise FileError('image-decode-failed',422) from None
            result['meta']['path']=path;result['meta']['name']=Path(path).name
            self.cache[key]=result
            while len(self.cache)>2:self.cache.popitem(last=False)
            return result

    @staticmethod
    def decode(source,extension,stretch):
        import numpy as np
        from PIL import Image,ImageOps
        meta=dict(format=extension.lstrip('.').upper(),frameType=None,exposureSeconds=None,observedAt=None,bayer=False)
        if extension in ['.fits','.fit','.fts']:
            from astropy.io import fits
            with fits.open(source,memmap=True,do_not_scale_image_data=True,lazy_load_hdus=True) as hdus:
                hdu=next((h for h in hdus if h.header.get('NAXIS',0) in [2,3]),None)
                if hdu is None:raise FileError('image-shape-unsupported',422)
                width,height=int(hdu.header['NAXIS1']),int(hdu.header['NAXIS2'])
                if width<=0 or height<=0 or width*height>64*1024*1024:raise FileError('image-too-large',413)
                if hdu.header['NAXIS']==3 and hdu.header.get('NAXIS3') not in [1,3]:raise FileError('image-shape-unsupported',422)
                data=hdu.data
                if data.ndim==3:
                    if data.shape[0] not in [1,3]:raise FileError('image-shape-unsupported',422)
                    data=np.moveaxis(data,0,-1)
                    if data.shape[-1]==1:data=data[:,:,0]
                pattern=str(hdu.header.get('BAYERPAT','')).strip().upper()
                if data.ndim==2 and pattern in ['RGGB','BGGR','GRBG','GBRG']:
                    # 2x2 RGB preview; do not alter or claim full-resolution debayered originals.
                    data=data[:height-height%2,:width-width%2]
                    xo=int(hdu.header.get('XBAYROFF',0))%2;yo=int(hdu.header.get('YBAYROFF',0))%2
                    channels={c:[] for c in 'RGB'}
                    for y in range(2):
                        for x in range(2):channels[pattern[((y+yo)%2)*2+(x+xo)%2]].append(data[y::2,x::2])
                    step=max(1,math.ceil(max(data.shape)/3200))
                    data=np.stack([np.mean([v[::step,::step].astype('float32') for v in channels[c]],axis=0) for c in 'RGB'],axis=-1)
                    meta['bayer']=True
                else:
                    step=max(1,math.ceil(max(width/1600,height/1200)))
                    data=data[::step,::step].astype('float32')
                data=np.asarray(data,dtype='float32')*float(hdu.header.get('BSCALE',1))+float(hdu.header.get('BZERO',0))
                meta.update(width=width,height=height,frameType=str(hdu.header.get('IMAGETYP',''))[:32] or None,
                            observedAt=str(hdu.header.get('DATE-OBS',''))[:40] or None)
                try:meta['exposureSeconds']=float(hdu.header.get('EXPTIME'))
                except (TypeError,ValueError):pass
                data=np.nan_to_num(data,nan=0,posinf=0,neginf=0)
                low,high=np.percentile(data,[.5,99.5]) if stretch=='auto' else (float(data.min()),float(data.max()))
                scaled=np.clip((data-low)/max(float(high-low),1e-9),0,1)
                if stretch=='auto':scaled=np.arcsinh(scaled*20)/np.arcsinh(20)
                image=Image.fromarray((scaled*255).astype('uint8'))
        elif extension in ['.jpg','.jpeg','.png','.tif','.tiff']:
            with Image.open(source) as value:
                if value.format not in ['JPEG','PNG','TIFF']:raise FileError('image-format-unsupported',415)
                if value.width*value.height>64*1024*1024:raise FileError('image-too-large',413)
                meta.update(width=value.width,height=value.height)
                image=ImageOps.exif_transpose(value).convert('RGB')
        elif extension in ['.cr2','.cr3','.nef','.arw','.dng','.raf','.orf','.rw2','.pef','.raw']:
            import rawpy
            with rawpy.imread(source) as raw:
                if raw.sizes.width*raw.sizes.height>64*1024*1024:raise FileError('image-too-large',413)
                meta.update(width=raw.sizes.width,height=raw.sizes.height)
                image=Image.fromarray(raw.postprocess(half_size=True,use_camera_wb=True,no_auto_bright=stretch!='auto',output_bps=8))
        else:raise FileError('image-format-unsupported',415)
        image.thumbnail((1600,1200))
        histogram=np.histogram(np.asarray(image.convert('L')),bins=64,range=(0,256))[0].tolist()
        meta.update(histogram=histogram,stretch=stretch,previewWidth=image.width,previewHeight=image.height)
        if meta['exposureSeconds'] is not None and not math.isfinite(meta['exposureSeconds']):meta['exposureSeconds']=None
        output=io.BytesIO();image.convert('RGB').save(output,'JPEG',quality=88)
        return dict(jpeg=output.getvalue(),meta=meta)
