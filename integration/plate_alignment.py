"""Offline single-image astrometry and target comparison. No hardware commands."""
import math,secrets,threading,time
from contextlib import nullcontext
from polar_alignment import PolarAlignment,PolarError,number,SOLVER_SLOT
from capture_files import FileError
from camera_control import CameraError


def target_values(data):
    if data is None:return None
    try:
        if not isinstance(data,dict) or set(data)!={'name','raDegrees','decDegrees','frame'}:raise ValueError()
        if data['frame'] not in ['ICRS','J2000']:raise ValueError()
        name=data['name']
        if not isinstance(name,str) or not 1<=len(name)<=120 or any(ord(c)<32 for c in name):raise ValueError()
        return dict(name=name,raDegrees=number(data['raDegrees'],0,360)%360,
                    decDegrees=number(data['decDegrees'],-90,90),frame=data['frame'])
    except (TypeError,ValueError,KeyError):raise PolarError('invalid-target',400) from None


def compare_target(solution,target,tolerance):
    if target is None:return None
    from astropy.coordinates import SkyCoord,FK5
    from astropy.time import Time
    import astropy.units as u
    # Catalog J2000 is FK5, not apparent coordinates of date from a mount.
    frame=FK5(equinox=Time('J2000')) if target['frame']=='J2000' else 'icrs'
    desired=SkyCoord(ra=target['raDegrees']*u.deg,dec=target['decDegrees']*u.deg,frame=frame).icrs
    center=SkyCoord(ra=solution['raDegrees']*u.deg,dec=solution['decDegrees']*u.deg,frame='icrs')
    distance=float(center.separation(desired).arcsec)
    # Great-circle separation/PA remain defined across RA=0 and near poles.
    pa=float(center.position_angle(desired).rad)
    return dict(target=dict(target),targetICRS=dict(raDegrees=float(desired.ra.deg),decDegrees=float(desired.dec.deg)),
                separationArcsec=distance,toleranceArcsec=tolerance,withinTolerance=distance<=tolerance,
                eastArcsec=distance*math.sin(pa),northArcsec=distance*math.cos(pa),
                offsetsAre='great-circle vector in local east/north sky directions; not motor commands',
                appliesTo='saved-image-only')


class PlateAlignment:
    def __init__(self,files,root=None,completed=lambda path:False,camera=None,mount=None,gate=None):
        self.solver=PolarAlignment(files,root,completed);self.solver.work_subdir='alignment'
        self.solve=self.solver.solve_file
        self.solve_reserved=self.solver._solve_file;self.camera=camera
        self.mount,self.gate=mount,gate;self.iterations=[]
        self.lock=threading.Lock();self.state='idle';self.result=None;self.error=None
        self.job=None;self.requests={};self.cancel=threading.Event();self.phase=None;self.capture_run=None

    def snapshot(self):
        with self.lock:
            available=self.solver.snapshot()
            return dict(schemaVersion=1,source='plate-alignment',simulated=False,
                        mountCommandsEnabled=self.mount is not None,state=self.state,job=self.job,result=self.result,error=self.error,
                        iterations=list(self.iterations),
                        phase=self.phase,captureRun=self.capture_run,captureSupported=self.camera is not None,
                        solverAvailable=available['solverAvailable'],indexesReady=available['indexesReady'])

    def command(self,action,body):
        if action not in ['solve','capture','goto','cancel']:raise PolarError('action-denied',404)
        if not isinstance(body,dict) or not isinstance(body.get('requestId'),str) or not 16<=len(body['requestId'])<=80:
            raise PolarError('invalid-request',400)
        with self.lock:
            key=body['requestId'];signature=repr((action,sorted(body.items())))
            if key in self.requests:
                previous,result=self.requests[key]
                if previous!=signature:raise PolarError('request-id-reused')
                return result
            if action=='cancel':self.cancel.set();result=dict(ok=True)
            else:
                if self.state=='solving':raise PolarError('alignment-busy')
                settings=None;path=body.get('path')
                cycle=None
                if action in ['capture','goto']:
                    if self.camera is None:raise PolarError('capture-unavailable')
                    settings=body.get('settings')
                    if not isinstance(settings,dict):raise PolarError('invalid-settings',400)
                    settings=dict(settings,quantity=1,frameType='LIGHT',encoding='FITS')
                else:
                    self.solver.files.parts(path)
                    if not isinstance(path,str) or not path.lower().endswith(('.fit','.fits','.fts')):
                        raise PolarError('alignment-needs-fits',400)
                target=target_values(body.get('target'))
                if action=='goto':
                    from polar_alignment import site_values
                    if not self.mount or target is None:raise PolarError('mount-unavailable')
                    if abs(target['decDegrees'])>80:raise PolarError('centering-near-pole',400)
                    attempts=body.get('attempts',3)
                    if type(attempts) is not int or not 1<=attempts<=5:raise PolarError('invalid-alignment-settings',400)
                    cycle=dict(observer=site_values(body.get('observer')),attempts=attempts)
                try:
                    tolerance=number(body.get('toleranceArcsec',30),1,3600)
                    fov=None if body.get('fov') is None else number(body['fov'],.1,120)
                except (ValueError,TypeError):raise PolarError('invalid-alignment-settings',400) from None
                self.cancel=threading.Event();self.job=secrets.token_hex(12);self.state='solving';self.result=None;self.error=None
                self.phase='preparing';self.capture_run=None;self.iterations=[]
                threading.Thread(target=self.worker,args=(path,fov,target,tolerance,self.job,self.cancel,settings,cycle),daemon=True).start()
                result=dict(ok=True,accepted=True,id=self.job)
            self.requests[key]=signature,result
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            return result

    def capture_file(self,settings,job,cancel):
        if cancel.is_set():raise PolarError('cancelled')
        self.phase='capturing'
        accepted=self.camera.command('start',dict(requestId='alignment-start-'+job,camera=settings.get('camera'),settings=settings))
        self.capture_run=accepted['id'];deadline=time.monotonic()+float(settings['exposure'])+120
        while True:
            if cancel.is_set() or time.monotonic()>deadline:
                # Abort only our own accepted run; never a replacement/external queue.
                if self.camera.run and self.camera.run.get('id')==self.capture_run and not self.camera.run.get('finished'):
                    try:self.camera.command('abort',dict(requestId='alignment-abort-'+job,camera=settings.get('camera')))
                    except CameraError:raise PolarError('capture-stop-unconfirmed') from None
                raise PolarError('cancelled' if cancel.is_set() else 'capture-timeout')
            state=self.camera.snapshot()
            if state.get('error'):raise PolarError('capture-state-unavailable')
            run=state.get('run')
            if not run or run.get('id')!=self.capture_run:raise PolarError('capture-ownership-lost')
            if run.get('latestImage'):
                if not run['latestImage'].lower().endswith(('.fits','.fit','.fts')):raise PolarError('alignment-needs-fits')
                return run['latestImage']
            if run.get('state') in ['Aborted','Error']:raise PolarError('capture-not-completed')
            if time.monotonic()>deadline-90 and run.get('state')=='Complete':raise PolarError('capture-file-unavailable')
            cancel.wait(.5)

    def worker(self,path,fov,target,tolerance,job,cancel,settings=None,cycle=None):
        try:
            with self.gate.hold(job) if self.gate else nullcontext():
                self.run_worker(path,fov,target,tolerance,job,cancel,settings,cycle)
        except CameraError as error:
            with self.lock:self.error=error.code;self.state='error';self.phase=None

    def run_worker(self,path,fov,target,tolerance,job,cancel,settings=None,cycle=None):
        reserved=False
        try:
            if settings is not None:
                # Reserve solver before taking an exposure, not after spending it.
                reserved=SOLVER_SLOT.acquire(blocking=False)
                if not reserved:raise PolarError('solver-busy')
            commanded=target
            for attempt in range(cycle['attempts'] if cycle else 1):
                if cycle:
                    self.phase='slewing';self.mount.slew_to(commanded,cycle['observer'],cancel)
                if settings is not None:path=self.capture_file(settings,job+str(attempt),cancel)
                self.phase='solving'
                solution=(self.solve_reserved if reserved else self.solve)(path,fov,cancel)
                if cancel.is_set():raise PolarError('cancelled')
                comparison=compare_target(solution,target,tolerance)
                result=dict(path=path,solution=solution,comparison=comparison)
                if not cycle:break
                self.iterations.append(dict(attempt=attempt+1,path=path,separationArcsec=comparison['separationArcsec']))
                with self.lock:self.result=result
                if comparison['withinTolerance']:break
                if attempt+1==cycle['attempts']:raise PolarError('centering-not-converged')
                commanded=corrected_target(commanded,solution,comparison['targetICRS'])
            with self.lock:
                if self.job==job:self.result=result;self.state='complete';self.phase=None
        except (PolarError,FileError,CameraError) as error:
            with self.lock:self.error=error.code;self.state='error';self.phase=None
        except Exception:
            with self.lock:self.error='alignment-processing-failed';self.state='error';self.phase=None
        finally:
            if reserved:SOLVER_SLOT.release()


def corrected_target(commanded,solution,desired):
    """Differential slewing: rotate the command by measured sky error, no Sync."""
    import numpy as np
    from astropy.coordinates import SkyCoord,FK5
    from astropy.time import Time
    import astropy.units as u
    actual=SkyCoord(ra=solution['raDegrees']*u.deg,dec=solution['decDegrees']*u.deg,frame='icrs')
    target=SkyCoord(ra=desired['raDegrees']*u.deg,dec=desired['decDegrees']*u.deg,frame='icrs')
    if actual.separation(target).deg>5:raise PolarError('centering-error-too-large')
    a=actual.cartesian.xyz.value;b=target.cartesian.xyz.value
    cross=np.cross(a,b);s=float(np.linalg.norm(cross));c=float(np.dot(a,b))
    if s<1e-12:return dict(commanded)
    axis=cross/s
    f=FK5(equinox=Time('J2000')) if commanded['frame']=='J2000' else 'icrs'
    v=SkyCoord(ra=commanded['raDegrees']*u.deg,dec=commanded['decDegrees']*u.deg,frame=f).icrs.cartesian.xyz.value
    v=v*c+np.cross(axis,v)*s+axis*np.dot(axis,v)*(1-c)
    return dict(name=commanded['name'],raDegrees=float(np.degrees(np.arctan2(v[1],v[0]))%360),
                decDegrees=float(np.degrees(np.arcsin(np.clip(v[2],-1,1)))),frame='ICRS')
