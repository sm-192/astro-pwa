"""Three solved images -> RA-axis estimate in the local horizontal frame.

Same geometric procedure described by KStars PolarAlign; this is a separate
manual-RA assistant, not the unexported native PAH GUI. No hardware commands.
"""
from pathlib import Path
import hashlib,math,os,secrets,shutil,signal,subprocess,threading,time
from capture_files import FileError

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
    def __init__(self,files,root=None,completed=lambda path:False):
        self.files=files;self.completed=completed
        self.root=Path(root or Path(__file__).resolve().parents[1]/'run')
        self.lock=threading.Lock();self.points=[];self.result=None;self.error=None;self.site=None
        self.state='idle';self.session=secrets.token_hex(8);self.cancel=threading.Event();self.requests={}
        self.work_subdir='polar'
        self.solve=self.solve_file

    def snapshot(self):
        with self.lock:
            config=self.root/'astrometry/astrometry.cfg'
            return dict(schemaVersion=1,source='polar-three-solves',nativeEkosPAH=False,automaticMountCommands=False,
                        state=self.state,session=self.session,points=list(self.points),result=self.result,error=self.error,
                        solverAvailable=bool(shutil.which('solve-field')),indexesReady=config.is_file(),
                        supportedFrames='FITS 2D with DATE-OBS UTC',observer=self.site)

    def command(self,action,body):
        if action not in ['reset','measure','cancel']:raise PolarError('action-denied',404)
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
                self.site=site;self.points=[];self.result=None;self.error=None;self.state='ready';result=dict(ok=True)
            else:
                if self.site is None:raise PolarError('observer-required')
                if len(self.points)>=3:raise PolarError('measurements-complete')
                path=body.get('path');self.files.parts(path)
                if not isinstance(path,str) or Path(path).suffix.lower() not in ['.fit','.fits','.fts']:raise PolarError('polar-needs-fits',400)
                if any(p['path']==path for p in self.points):raise PolarError('duplicate-measurement')
                try:fov=None if body.get('fov') is None else number(body['fov'],.1,120)
                except (ValueError,TypeError):raise PolarError('invalid-field',400) from None
                self.cancel=threading.Event();self.state='solving';self.error=None
                threading.Thread(target=self.worker,args=(path,fov,self.session,self.cancel),daemon=True).start()
                result=dict(ok=True,accepted=True)
            self.requests[key]=signature,result
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            return result

    def worker(self,path,fov,session,cancel):
        try:
            point=self.solve(path,fov,cancel)
            if cancel.is_set():raise PolarError('cancelled')
            with self.lock:
                if session!=self.session:return
                if any(p['sha256']==point['sha256'] for p in self.points):raise PolarError('duplicate-measurement')
                candidate=self.points+[dict(point,path=path)]
                result=axis_result(candidate,self.site) if len(candidate)==3 else None
                self.points=candidate;self.result=result;self.state='complete' if result else 'ready'
        except (PolarError,FileError) as error:
            with self.lock:self.error=error.code;self.state='ready' if self.site else 'idle'
        except Exception:
            with self.lock:self.error='polar-processing-failed';self.state='ready' if self.site else 'idle'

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
        return result
