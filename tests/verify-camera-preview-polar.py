"""Offline fixture verification. No camera, driver or mount commands."""
from pathlib import Path
import sys,tempfile,hashlib,io,time,math,threading,json,urllib.request,urllib.error,xml.etree.ElementTree as ET
from unittest.mock import patch
assert sys.platform.startswith('linux'),'Run on the Pi; no Windows preview server'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import numpy as np
from PIL import Image
from astropy.io import fits
from astropy.coordinates import SkyCoord,EarthLocation,AltAz
from astropy.time import Time
from astropy.utils import iers
import astropy.units as u
from image_preview import ImagePreview
from capture_files import CaptureFiles,FileError
from polar_alignment import PolarAlignment,PolarError,axis_result,site_values
from camera_control import capabilities,configuration,sequence_xml,CameraError,CameraController
import readonly_api as api
iers.conf.auto_download=False;iers.conf.auto_max_age=None

def fail(code,fn):
    try:fn()
    except (PolarError,FileError,CameraError) as error:assert error.code==code,(code,error.code)
    else:raise AssertionError(code)

def solutions(latitude,alt_error=1,az_error=.5,angles=(0,30,60)):
    site=site_values(dict(latitude=latitude,longitude=40,height=0,pressure=0))
    target=0 if latitude>0 else 180
    az,alt=np.deg2rad([target+az_error,abs(latitude)+alt_error])
    axis=np.array([np.cos(alt)*np.sin(az),np.cos(alt)*np.cos(az),np.sin(alt)])
    point=np.array([.5,.4,.7681145748]);point/=np.linalg.norm(point)
    location=EarthLocation.from_geodetic(site['longitude']*u.deg,latitude*u.deg,0*u.m)
    points=[]
    for i,angle in enumerate(angles):
        a=np.deg2rad(angle);v=point*np.cos(a)+np.cross(axis,point)*np.sin(a)+axis*np.dot(axis,point)*(1-np.cos(a))
        t=Time('2026-11-24T20:00:00')+i*60*u.s
        sky=SkyCoord(az=np.arctan2(v[0],v[1])*u.rad,alt=np.arcsin(v[2])*u.rad,frame=AltAz(location=location,obstime=t,pressure=0*u.hPa)).icrs
        points.append(dict(raDegrees=sky.ra.deg,decDegrees=sky.dec.deg,utc=t.isot,sha256=str(i)))
    return site,points

for latitude in [30,-30]:
    site,points=solutions(latitude)
    result=axis_result(points,site)
    assert abs(result['altErrorArcmin']-60)<.01,result
    assert abs(result['azErrorArcmin']-30)<.01,result
    assert result['automaticMountCommands'] is False
    _,too_close=solutions(latitude,angles=(0,.000001,.000002))
    fail('rotation-too-small',lambda:axis_result(too_close,site))
    _,poor=solutions(latitude,angles=(0,1,2))
    fail('poor-rotation-geometry',lambda:axis_result(poor,site))
    bad=[dict(points[0],utc='2026-11-24T20:00:00')]*3
    fail('invalid-measurement-times',lambda:axis_result(bad,site))
    fail('need-three-measurements',lambda:axis_result(points[:2],site))
fail('invalid-observer',lambda:site_values(dict(latitude=90,longitude=0,height=0,pressure=0)))

vectors={'CCD_EXPOSURE':dict(permission='rw',elements=[dict(name='CCD_EXPOSURE_VALUE',min='.001',max='3600')]),
         'CCD_FRAME_TYPE':dict(elements=[dict(name='FRAME_LIGHT',label='Light',value='On')]),
         'CCD_TRANSFER_FORMAT':dict(elements=[dict(name='FORMAT_FITS',label='FITS',value='On')])}
for key in ['GAIN','OFFSET']:vectors['CCD_'+key]=dict(permission='rw',elements=[dict(name=key,min='0',max='500',step='1',value='10')])
caps=capabilities(vectors);assert caps['controls']['gain']['value']==10
assert caps['exposure']==dict(min=.001,max=3600),'Gain/offset must not replace exposure limits'
settings=dict(camera='Dedicated CCD',exposure=2,quantity=1,frameType='LIGHT',target='M42',isoIndex=None,formatId=None,encoding='FITS',separateFolders=True,gain=200,offset=20)
configured=configuration(settings,caps);xml,_=sequence_xml(configured,Path('/safe'),'24112026');job=ET.fromstring(xml).find('Job')
assert job.findtext("Properties/PropertyVector[@name='CCD_GAIN']/OneElement[@name='GAIN']")=='200.0'
fail('invalid-settings',lambda:configuration(dict(settings,gain=501),caps))
fail('invalid-settings',lambda:configuration(dict(settings,gain=True),caps))

with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)/'captures';root.mkdir()
    data=np.arange(96*64,dtype=np.uint16).reshape(64,96);data[30,30]=50000
    header=fits.Header();header['DATE-OBS']='2026-11-24T20:00:00';header['EXPTIME']=2;header['IMAGETYP']='Light'
    path=root/'light-test.fits';fits.writeto(path,data,header)
    original=hashlib.sha256(path.read_bytes()).hexdigest()
    files=CaptureFiles(root);preview=ImagePreview(files)
    rendered=preview.render(path.name);assert rendered['meta']['width']==96 and sum(rendered['meta']['histogram'])==96*64
    assert rendered['meta']['exposureSeconds']==2
    with Image.open(io.BytesIO(rendered['jpeg'])) as image:assert image.size==(96,64)
    assert rendered['jpeg']!=preview.render(path.name,'linear')['jpeg']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==original,'Original was altered'
    # A confirmed frame may be previewed while the following frame is writing;
    # downloads and unconfirmed files must remain blocked for the whole run.
    controller=CameraController(root=root)
    controller.run=dict(relative='session',prefix='light-m42-24112026',observed_completed=1)
    active=root/'session';active.mkdir()
    for i in [1,2]:(active/f'light-m42-24112026-{i:04}.fits').write_bytes(path.read_bytes())
    guarded=CaptureFiles(root,lambda:'session')
    current='session/light-m42-24112026-0001.fits'
    fail('capture-writing',lambda:guarded.open_file(current))
    guarded_preview=ImagePreview(guarded,controller.completed_image)
    assert guarded_preview.render(current)['meta']['width']==96
    fail('capture-writing',lambda:guarded_preview.render('session/light-m42-24112026-0002.fits'))
    assert controller.latest_image()==current
    header['BAYERPAT']='RGGB';fits.writeto(root/'bayer.fits',data,header)
    assert preview.render('bayer.fits')['meta']['bayer'] is True
    (root/'notes.txt').write_text('not an image');fail('image-format-unsupported',lambda:preview.render('notes.txt'))
    site,points=solutions(-30)
    polar=PolarAlignment(files,root=Path(folder)/'run')
    fail('observer-required',lambda:polar.command('measure',dict(requestId='a'*20,path=path.name)))
    polar.command('reset',dict(requestId='b'*20,observer=site))
    def fake_solve(path,fov,cancel):
        i=int(path[0]);return dict(points[i])
    polar.solve=fake_solve
    for i in range(3):
        body=dict(requestId=('measurement'+str(i)).ljust(20,'-'),path=str(i)+'.fits',fov=25)
        polar.command('measure',body);polar.command('measure',body)
        for _ in range(200):
            if polar.snapshot()['state']!='solving':break
            time.sleep(.01)
    assert polar.snapshot()['state']=='complete' and len(polar.snapshot()['points'])==3
    assert abs(polar.snapshot()['result']['altErrorArcmin']-60)<.01
    fail('measurements-complete',lambda:polar.command('measure',dict(requestId='c'*20,path=path.name)))

    server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    try:
        with patch.object(api,'PREVIEW',preview),patch.object(api,'POLAR',polar):
            with urllib.request.urlopen(base+'/pwa/bridge/files/preview?path=light-test.fits') as response:
                assert response.headers.get_content_type()=='image/jpeg' and response.read()[:2]==b'\xff\xd8'
            with urllib.request.urlopen(base+'/pwa/bridge/files/image-info?path=light-test.fits') as response:
                assert json.load(response)['frameType']=='Light'
            with urllib.request.urlopen(base+'/pwa/bridge/polar') as response:assert json.load(response)['automaticMountCommands'] is False
            req=urllib.request.Request(base+'/pwa/bridge/polar/reset',method='POST',data=b'{}',headers={'Content-Type':'application/json','Origin':base})
            try:urllib.request.urlopen(req)
            except urllib.error.HTTPError as error:assert error.code==403
            else:raise AssertionError('Polar command accepted without CSRF')
    finally:server.shutdown();server.server_close();thread.join()
print('PASS: FITS auto/linear stretch, Bayer preview, histogram, originals unchanged, image HTTP and CSRF')
print('PASS: three-solve polar axis north/south, signed corrections, observer/times validation, idempotent asynchronous workflow; no hardware')
