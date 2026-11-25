"""Three solved images -> RA-axis estimate in the local horizontal frame.

Same geometric procedure described by KStars PolarAlign; this is a separate
manual-RA assistant, not the unexported native PAH GUI. No hardware commands.
"""
from pathlib import Path
import hashlib,math,os,secrets,shutil,signal,subprocess,threading,time
from capture_files import FileError
from contextlib import nullcontext
from camera_control import CameraError

# One local solver at a time across polar and single-image workflows.
SOLVER_SLOT=threading.BoundedSemaphore(1)


class PolarError(Exception):
    def __init__(self,code,status=409):
        super().__init__(code);self.code,self.status=code,status


def number(value,lo,hi):
    if isinstance(value,bool):raise ValueError()
    value=float(value)
    if not math.isfinite(value) or not lo<=value<=hi:raise ValueError()
    return value


def site_values(data):
    try:
        if not isinstance(data,dict) or set(data)!={'latitude','longitude','height','pressure'}:raise ValueError()
        result=dict(latitude=number(data['latitude'],-89,89),longitude=number(data['longitude'],-180,180),
                    height=number(data['height'],-500,9000),pressure=number(data['pressure'],0,1100))
        if abs(result['latitude'])<.1:raise ValueError()
        return result
    except (ValueError,TypeError,KeyError):raise PolarError('invalid-observer',400) from None


def axis_result(points,site):
    import numpy as np
    from astropy.coordinates import SkyCoord,EarthLocation,AltAz
    from astropy.time import Time
    from astropy.utils import iers
    import astropy.units as u
    iers.conf.auto_download=False;iers.conf.auto_max_age=None
    if len(points)!=3:raise PolarError('need-three-measurements')
    location=EarthLocation.from_geodetic(site['longitude']*u.deg,site['latitude']*u.deg,site['height']*u.m)
    vectors=[];times=[]
    for point in points:
        t=Time(point['utc'],format='isot',scale='utc');times.append(float(t.unix))
        horizontal=SkyCoord(ra=point['raDegrees']*u.deg,dec=point['decDegrees']*u.deg,frame='icrs').transform_to(
            AltAz(obstime=t,location=location,pressure=site['pressure']*u.hPa,temperature=10*u.deg_C))
        az,alt=horizontal.az.rad,horizontal.alt.rad
        vectors.append(np.array([math.cos(alt)*math.sin(az),math.cos(alt)*math.cos(az),math.sin(alt)]))
    if not times[0]<times[1]<times[2] or times[2]-times[0]>1800:raise PolarError('invalid-measurement-times')
    a,b=vectors[1]-vectors[0],vectors[2]-vectors[0]
    na,nb=np.linalg.norm(a),np.linalg.norm(b)
    if min(na,nb,np.linalg.norm(vectors[2]-vectors[1]))<math.radians(.02):raise PolarError('rotation-too-small')
    normal=np.cross(a,b);length=np.linalg.norm(normal);conditioning=float(length/(na*nb))
    lengths=[na,nb,np.linalg.norm(vectors[2]-vectors[1])]
    if conditioning<.1 or min(lengths)/max(lengths)<.15:raise PolarError('poor-rotation-geometry')
    axis=normal/length;latitude=math.radians(site['latitude'])
    pole=np.array([0,math.cos(latitude),math.sin(latitude)])*(1 if latitude>0 else -1)
    if np.dot(axis,pole)<0:axis=-axis
    az=math.degrees(math.atan2(axis[0],axis[1]))%360;alt=math.degrees(math.asin(float(np.clip(axis[2],-1,1))))
    az_error=(az-(0 if latitude>0 else 180)+180)%360-180;alt_error=alt-abs(site['latitude'])
    total=math.degrees(math.acos(float(np.clip(np.dot(axis,pole),-1,1))))
    if total>15:raise PolarError('axis-too-far-from-pole')
    return dict(axisAzDegrees=az,axisAltDegrees=alt,azErrorArcmin=az_error*60,altErrorArcmin=alt_error*60,
                totalErrorArcmin=total*60,hemisphere='north' if latitude>0 else 'south',
                conditioning=conditioning,refraction=site['pressure']>0,estimated=True,
                procedure='three-solves-manual-RA',automaticMountCommands=False)


class PolarAlignment:
    def __init__(self,files,root=None,completed=lambda path:False,camera=None,gate=None):
        self.files=files;self.completed=completed
        self.root=Path(root or Path(__file__).resolve().parents[1]/'run')
        self.lock=threading.Lock();self.points=[];self.result=None;self.error=None;self.site=None
        self.state='idle';self.session=secrets.token_hex(8);self.cancel=threading.Event();self.requests={}
        self.work_subdir='polar'
        self.solve=self.solve_file
        self.camera,self.gate=camera,gate;self.phase=None;self.capture_run=None
        self.refresh_data=None;self.refresh_count=0;self.refresh_tracking=None
        self.tracking_reader=lambda:None

    def snapshot(self):
        with self.lock:
            config=self.root/'astrometry/astrometry.cfg'
            return dict(schemaVersion=1,source='polar-three-solves',nativeEkosPAH=False,automaticMountCommands=False,
                        state=self.state,session=self.session,points=list(self.points),result=self.refresh_data['result'] if self.refresh_data else self.result,error=self.error,
                        initialResult=self.result,refresh=self.refresh_data,refreshCount=self.refresh_count,
                        phase=self.phase,captureRun=self.capture_run,captureSupported=self.camera is not None,
                        solverAvailable=bool(shutil.which('solve-field')),indexesReady=config.is_file(),
                        supportedFrames='FITS 2D with DATE-OBS UTC',observer=self.site)

    def command(self,action,body):
        if action not in ['reset','measure','capture','refresh','capture-refresh','cancel']:raise PolarError('action-denied',404)
        if not isinstance(body,dict) or not isinstance(body.get('requestId'),str) or not 16<=len(body['requestId'])<=80:
            raise PolarError('invalid-request',400)
        with self.lock:
            key=body['requestId'];signature=repr((action,sorted(body.items())))
            if key in self.requests:
                previous,result=self.requests[key]
                if previous!=signature:raise PolarError('request-id-reused')
                return result
            if action=='cancel':
                self.cancel.set();result=dict(ok=True)
            elif self.state=='solving':raise PolarError('polar-busy')
            elif action=='reset':
                site=site_values(body.get('observer'));self.session=secrets.token_hex(8)
                self.site=site;self.points=[];self.result=None;self.error=None;self.state='ready'
                self.refresh_data=None;self.refresh_count=0;self.refresh_tracking=None;result=dict(ok=True)
            else:
                if self.site is None:raise PolarError('observer-required')
                refresh=action in ['refresh','capture-refresh'];capture=action in ['capture','capture-refresh']
                if refresh and len(self.points)!=3:raise PolarError('need-three-measurements')
                if not refresh and len(self.points)>=3:raise PolarError('measurements-complete')
                tracking=body.get('tracking','sidereal')
                if tracking not in ['sidereal','stopped']:raise PolarError('invalid-tracking-mode',400)
                if refresh and self.refresh_tracking not in [None,tracking]:raise PolarError('tracking-mode-changed')
                if refresh:
                    observed=self.tracking_reader()
                    if observed is not None and observed!=(tracking=='sidereal'):raise PolarError('tracking-mode-mismatch')
                settings=None;path=body.get('path')
                if capture:
                    if self.camera is None or not isinstance(body.get('settings'),dict):raise PolarError('capture-unavailable')
                    settings=dict(body['settings'],quantity=1,frameType='LIGHT',encoding='FITS')
                else:
                    self.files.parts(path)
                    if not isinstance(path,str) or Path(path).suffix.lower() not in ['.fit','.fits','.fts']:raise PolarError('polar-needs-fits',400)
                    if any(p['path']==path for p in self.points) or self.refresh_data and self.refresh_data['path']==path:raise PolarError('duplicate-measurement')
                try:fov=None if body.get('fov') is None else number(body['fov'],.1,120)
                except (ValueError,TypeError):raise PolarError('invalid-field',400) from None
                self.cancel=threading.Event();self.state='solving';self.error=None
                threading.Thread(target=self.worker,args=(path,fov,self.session,self.cancel,refresh,settings,tracking),daemon=True).start()
                result=dict(ok=True,accepted=True)
            self.requests[key]=signature,result
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            return result

    def worker(self,path,fov,session,cancel,refresh=False,settings=None,tracking='sidereal'):
        try:
            with self.gate.hold('polar-'+session) if self.gate else nullcontext():
                self.run_worker(path,fov,session,cancel,refresh,settings,tracking)
        except Exception as error:
            with self.lock:self.error=getattr(error,'code','polar-processing-failed');self.state='complete' if len(self.points)==3 else 'ready';self.phase=None

    def run_worker(self,path,fov,session,cancel,refresh,settings,tracking):
        reserved=False
        try:
            if settings is not None:
                from plate_alignment import PlateAlignment
                reserved=SOLVER_SLOT.acquire(blocking=False)
                if not reserved:raise PolarError('solver-busy')
                path=PlateAlignment.capture_file(self,settings,secrets.token_hex(12),cancel)
            self.phase='solving'
            point=(self._solve_file if reserved else self.solve)(path,fov,cancel)
            if cancel.is_set():raise PolarError('cancelled')
            with self.lock:
                if session!=self.session:return
                if any(p['sha256']==point['sha256'] for p in self.points):raise PolarError('duplicate-measurement')
                if refresh:
                    if self.refresh_data:
                        from astropy.time import Time
                        if Time(point['utc'])<=Time(self.refresh_data['point']['utc']):raise PolarError('invalid-measurement-times')
                    if self.refresh_data and self.refresh_data['point']['sha256']==point['sha256']:raise PolarError('duplicate-measurement')
                    self.refresh_data=polar_refresh(self.points[-1],point,self.result,self.site,tracking)
                    self.refresh_data.update(path=path,point=point);self.refresh_count+=1;self.refresh_tracking=tracking;self.state='complete'
                else:
                    candidate=self.points+[dict(point,path=path)]
                    result=axis_result(candidate,self.site) if len(candidate)==3 else None
                    self.points=candidate;self.result=result;self.state='complete' if result else 'ready'
                self.phase=None
        except (PolarError,FileError,CameraError) as error:
            with self.lock:self.error=error.code;self.state='complete' if len(self.points)==3 else 'ready' if self.site else 'idle';self.phase=None
        except Exception:
            with self.lock:self.error='polar-processing-failed';self.state='complete' if len(self.points)==3 else 'ready' if self.site else 'idle';self.phase=None
        finally:
            if reserved:SOLVER_SLOT.release()

    def solve_file(self,path,fov,cancel):
        if not SOLVER_SLOT.acquire(blocking=False):raise PolarError('solver-busy')
        try:return self._solve_file(path,fov,cancel)
        finally:SOLVER_SLOT.release()

    def _solve_file(self,path,fov,cancel):
        from astropy.utils import iers
        iers.conf.auto_download=False;iers.conf.auto_max_age=None
        from astropy.io import fits
        from astropy.time import Time
        from astropy.wcs import WCS
        solver=shutil.which('solve-field');config=self.root/'astrometry/astrometry.cfg'
        if not solver:raise PolarError('solver-unavailable',503)
        if not config.is_file():raise PolarError('indexes-unavailable',503)
        if cancel.is_set():raise PolarError('cancelled')
        folder=self.root/self.work_subdir/self.session/secrets.token_hex(6);folder.mkdir(parents=True)
        source_path=folder/'input.fits'
        with self.files.open_file(path,allow_completed=self.completed(path)) as source:
            if os.fstat(source.fileno()).st_size>512*1024*1024:raise PolarError('image-too-large',413)
            with source_path.open('xb') as out:shutil.copyfileobj(source,out,1024*1024)
        with fits.open(source_path,memmap=True) as hdus:
            h=hdus[0].header
            if h.get('NAXIS')!=2 or h.get('NAXIS1',0)*h.get('NAXIS2',0)>64*1024*1024:raise PolarError('polar-needs-fits',400)
            try:
                if str(h.get('TIMESYS','UTC')).upper()!='UTC':raise ValueError()
                observed=Time(h['DATE-OBS'],format='isot',scale='utc')
                exposure=number(h.get('EXPTIME',0),0,86400)
                observed=Time(observed.unix+exposure/2,format='unix',scale='utc')
            except Exception:raise PolarError('fits-utc-required',400) from None
            width,height=h['NAXIS1'],h['NAXIS2']
        command=[solver,'--backend-config',str(config),'--no-plots','--no-verify','--overwrite',
                 '--cpulimit','60','--downsample','2','--new-fits','none','--dir',str(folder),
                 '--wcs',str(folder/'solution.wcs'),'--solved',str(folder/'solution.solved')]
        if fov is not None:command+=['--scale-units','degwidth','--scale-low',str(fov*.7),'--scale-high',str(fov*1.3)]
        command.append(str(source_path))
        process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        deadline=time.monotonic()+90
        try:
            while process.poll() is None:
                if cancel.is_set() or time.monotonic()>deadline:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:process.wait(3)
                    except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
                    raise PolarError('cancelled' if cancel.is_set() else 'solver-timeout')
                time.sleep(.2)
        finally:
            if process.poll() is None:os.killpg(process.pid,signal.SIGKILL);process.wait()
        if process.returncode or not (folder/'solution.solved').is_file() or (folder/'solution.solved').read_bytes()[:1]!=b'\x01':
            raise PolarError('image-not-solved')
        header=fits.getheader(folder/'solution.wcs')
        header['NAXIS']=2;header['NAXIS1']=width;header['NAXIS2']=height
        wcs=WCS(header).celestial
        coordinate=wcs.pixel_to_world((width-1)/2,(height-1)/2).icrs
        cx,cy=(width-1)/2,(height-1)/2
        up=wcs.pixel_to_world(cx,cy+1).icrs
        right=wcs.pixel_to_world(cx+1,cy).icrs
        left_edge=wcs.pixel_to_world(-.5,cy).icrs;right_edge=wcs.pixel_to_world(width-.5,cy).icrs
        bottom_edge=wcs.pixel_to_world(cx,-.5).icrs;top_edge=wcs.pixel_to_world(cx,height-.5).icrs
        result=dict(raDegrees=number(coordinate.ra.deg,0,360)%360,decDegrees=number(coordinate.dec.deg,-90,90),utc=observed.isot,
                    sha256=hashlib.sha256(source_path.read_bytes()).hexdigest(),width=width,height=height,
                    source='astrometry.net-local',frame='ICRS',
                    scaleXArcsec=number(coordinate.separation(right).arcsec,1e-8,36000),
                    scaleYArcsec=number(coordinate.separation(up).arcsec,1e-8,36000),
                    fitsYPositionAngleDegrees=number(coordinate.position_angle(up).deg,0,360),
                    fieldWidthDegrees=number(left_edge.separation(right_edge).deg,1e-8,180),
                    fieldHeightDegrees=number(bottom_edge.separation(top_edge).deg,1e-8,180))
        allowed=lambda k:bool(__import__('re').fullmatch(r'(?:CRPIX|CRVAL|CTYPE|CUNIT|CDELT)[12]|(?:CD|PC)[12]_[12]|RADESYS|EQUINOX|LONPOLE|LATPOLE|(?:A|B|AP|BP)_(?:ORDER|\d+_\d+)|PV[12]_\d+',k))
        result['wcs']={k:header[k] for k in header if allowed(k)}
        return result


def polar_refresh(reference,current,initial,site,tracking):
    """Recover adjusted axis from solved image orientation, with RA tracking model."""
    import numpy as np
    from astropy.coordinates import SkyCoord,EarthLocation,AltAz
    from astropy.time import Time
    from astropy.wcs import WCS
    from astropy.utils import iers
    import astropy.units as u
    iers.conf.auto_download=False;iers.conf.auto_max_age=None
    location=EarthLocation.from_geodetic(site['longitude']*u.deg,site['latitude']*u.deg,site['height']*u.m)
    def frame(point):
        sky=SkyCoord(ra=point['raDegrees']*u.deg,dec=point['decDegrees']*u.deg,frame='icrs')
        up=sky.directional_offset_by(point['fitsYPositionAngleDegrees']*u.deg,1*u.arcmin)
        horizon=AltAz(obstime=Time(point['utc']),location=location,pressure=site['pressure']*u.hPa)
        def vec(value):
            h=value.transform_to(horizon);a,b=h.az.rad,h.alt.rad
            return np.array([np.cos(b)*np.sin(a),np.cos(b)*np.cos(a),np.sin(b)])
        z=vec(sky);y=vec(up);y-=z*np.dot(z,y);y/=np.linalg.norm(y);x=np.cross(y,z)
        return np.column_stack([x,y,z])
    dt=float((Time(current['utc'])-Time(reference['utc'])).sec)
    if not 0<dt<=900:raise PolarError('refresh-time-window')
    if 'wcs' not in current or 'fitsYPositionAngleDegrees' not in reference:raise PolarError('refresh-orientation-required')
    az,alt=np.deg2rad([initial['axisAzDegrees'],initial['axisAltDegrees']])
    axis=np.array([np.cos(alt)*np.sin(az),np.cos(alt)*np.cos(az),np.sin(alt)])
    angle=-2*np.pi*dt/86164.0905 if tracking=='sidereal' else 0
    def rotation(n,theta):
        k=np.array([[0,-n[2],n[1]],[n[2],0,-n[0]],[-n[1],n[0],0]])
        return np.eye(3)*np.cos(theta)+(1-np.cos(theta))*np.outer(n,n)+np.sin(theta)*k
    predicted=rotation(axis,angle)@frame(reference);actual=frame(current)
    adjusted=actual@predicted.T@axis;adjusted/=np.linalg.norm(adjusted)
    latitude=np.deg2rad(site['latitude']);pole=np.array([0,np.cos(latitude),np.sin(latitude)])*(1 if latitude>0 else -1)
    total=float(np.arccos(np.clip(np.dot(adjusted,pole),-1,1)))
    if np.rad2deg(total)>15:raise PolarError('refresh-too-far')
    az=float(np.rad2deg(np.arctan2(adjusted[0],adjusted[1]))%360);alt=float(np.rad2deg(np.arcsin(adjusted[2])))
    result=dict(initial,axisAzDegrees=az,axisAltDegrees=alt,azErrorArcmin=((az-(0 if latitude>0 else 180)+180)%360-180)*60,
                altErrorArcmin=(alt-abs(site['latitude']))*60,totalErrorArcmin=float(np.rad2deg(total)*60),procedure='three-solves-plus-WCS-refresh')
    cross=np.cross(adjusted,pole);length=np.linalg.norm(cross)
    desired=rotation(cross/length,total)@actual[:,2] if length>1e-12 else actual[:,2]
    desired_h=SkyCoord(az=np.arctan2(desired[0],desired[1])*u.rad,alt=np.arcsin(np.clip(desired[2],-1,1))*u.rad,
                       frame=AltAz(obstime=Time(current['utc']),location=location,pressure=site['pressure']*u.hPa)).icrs
    x,y=WCS(current['wcs']).celestial.world_to_pixel(desired_h)
    if not np.isfinite(x+y):raise PolarError('refresh-target-outside-projection')
    return dict(result=result,targetPixel=[float(x),float(y)],centerPixel=[(current['width']-1)/2,(current['height']-1)/2],
                width=current['width'],height=current['height'],tracking=tracking,utc=current['utc'],estimated=True)
