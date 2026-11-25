"""Offline single-image astrometry and target comparison. No hardware commands."""
import math,secrets,threading
from polar_alignment import PolarAlignment,PolarError,number
from capture_files import FileError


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
    def __init__(self,files,root=None,completed=lambda path:False):
        self.solver=PolarAlignment(files,root,completed);self.solver.work_subdir='alignment'
        self.solve=self.solver.solve_file
        self.lock=threading.Lock();self.state='idle';self.result=None;self.error=None
        self.job=None;self.requests={};self.cancel=threading.Event()

    def snapshot(self):
        with self.lock:
            available=self.solver.snapshot()
            return dict(schemaVersion=1,source='plate-alignment',simulated=False,
                        mountCommandsEnabled=False,state=self.state,job=self.job,result=self.result,error=self.error,
                        solverAvailable=available['solverAvailable'],indexesReady=available['indexesReady'])

    def command(self,action,body):
        if action not in ['solve','cancel']:raise PolarError('action-denied',404)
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
                path=body.get('path');self.solver.files.parts(path)
                if not isinstance(path,str) or not path.lower().endswith(('.fit','.fits','.fts')):
                    raise PolarError('alignment-needs-fits',400)
                target=target_values(body.get('target'))
                try:
                    tolerance=number(body.get('toleranceArcsec',30),1,3600)
                    fov=None if body.get('fov') is None else number(body['fov'],.1,120)
                except (ValueError,TypeError):raise PolarError('invalid-alignment-settings',400) from None
                self.cancel=threading.Event();self.job=secrets.token_hex(12);self.state='solving';self.result=None;self.error=None
                threading.Thread(target=self.worker,args=(path,fov,target,tolerance,self.job,self.cancel),daemon=True).start()
                result=dict(ok=True,accepted=True,id=self.job)
            self.requests[key]=signature,result
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            return result

    def worker(self,path,fov,target,tolerance,job,cancel):
        try:
            solution=self.solve(path,fov,cancel)
            if cancel.is_set():raise PolarError('cancelled')
            result=dict(path=path,solution=solution,comparison=compare_target(solution,target,tolerance))
            with self.lock:
                if self.job==job:self.result=result;self.state='complete'
        except (PolarError,FileError) as error:
            with self.lock:self.error=error.code;self.state='error'
        except Exception:
            with self.lock:self.error='alignment-processing-failed';self.state='error'
