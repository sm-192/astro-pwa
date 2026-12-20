"""Fixtures only: native mount contract, centering, polar-refresh geometry, locks."""
from pathlib import Path
import sys,threading,time,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import numpy as np
from astropy.coordinates import SkyCoord,EarthLocation,AltAz
from astropy.time import Time
from astropy.utils import iers
import astropy.units as u
from mount_control import MountController,MountBus,sky_position
from camera_control import CameraError
from operation_gate import OperationGate
from plate_alignment import PlateAlignment
from polar_alignment import polar_refresh,PolarError
from capture_files import CaptureFiles
iers.conf.auto_download=False;iers.conf.auto_max_age=None


def fail(code,fn):
    try:fn()
    except (CameraError,PolarError) as e:assert e.code==code,(e.code,code)
    else:raise AssertionError(code)


def rotate(axis,angle):
    k=np.array([[0,-axis[2],axis[1]],[axis[2],0,-axis[0]],[-axis[1],axis[0],0]])
    return np.eye(3)*np.cos(angle)+(1-np.cos(angle))*np.outer(axis,axis)+np.sin(angle)*k


def solution_from_basis(basis,t,site):
    loc=EarthLocation.from_geodetic(site['longitude']*u.deg,site['latitude']*u.deg,0*u.m)
    def sky(v):
        return SkyCoord(az=np.arctan2(v[0],v[1])*u.rad,alt=np.arcsin(v[2])*u.rad,
                        frame=AltAz(obstime=t,location=loc,pressure=0*u.hPa)).icrs
    center=sky(basis[:,2]);v=basis[:,2]+basis[:,1]*1e-5;v/=np.linalg.norm(v);up=sky(v)
    pa=float(center.position_angle(up).deg);a=np.deg2rad(pa);scale=.01
    return dict(raDegrees=center.ra.deg,decDegrees=center.dec.deg,utc=t.isot,width=800,height=600,
                fitsYPositionAngleDegrees=pa,wcs=dict(CTYPE1='RA---TAN',CTYPE2='DEC--TAN',CRVAL1=center.ra.deg,CRVAL2=center.dec.deg,
                CRPIX1=400.5,CRPIX2=300.5,CD1_1=-scale*np.cos(a),CD1_2=scale*np.sin(a),CD2_1=scale*np.sin(a),CD2_2=scale*np.cos(a),RADESYS='ICRS'))


for latitude in [30,-30]:
    site=dict(latitude=latitude,longitude=40,height=0,pressure=0);az0=0 if latitude>0 else 180
    az,alt=np.deg2rad([az0+.5,abs(latitude)+1]);axis=np.array([np.cos(alt)*np.sin(az),np.cos(alt)*np.cos(az),np.sin(alt)])
    lat=np.deg2rad(latitude);pole=np.array([0,np.cos(lat),np.sin(lat)])*(1 if lat>0 else -1)
    z=np.array([.3,-.4,np.sqrt(.75)]);y=np.array([0.,0.,1.]);y-=z*np.dot(y,z);y/=np.linalg.norm(y);basis=np.column_stack([np.cross(y,z),y,z])
    t0=Time('2026-11-25T02:00:00');reference=solution_from_basis(basis,t0,site)
    initial=dict(axisAzDegrees=az0+.5,axisAltDegrees=abs(latitude)+1,estimated=True)
    n=np.cross(axis,pole);angle=np.arccos(np.dot(axis,pole));correction=rotate(n/np.linalg.norm(n),angle)
    for tracking in ['sidereal','stopped']:
        advance=rotate(axis,-2*np.pi*120/86164.0905) if tracking=='sidereal' else np.eye(3)
        current=solution_from_basis(correction@advance@basis,t0+120*u.s,site)
        result=polar_refresh(reference,current,initial,site,tracking)
        assert result['result']['totalErrorArcmin']<.1,result['result']
        assert np.linalg.norm(np.array(result['targetPixel'])-[399.5,299.5])<.2,result['targetPixel']
        unchanged=solution_from_basis(advance@basis,t0+120*u.s,site)
        result=polar_refresh(reference,unchanged,initial,site,tracking)
        assert abs(result['result']['altErrorArcmin']-60)<.1
    fail('refresh-time-window',lambda:polar_refresh(reference,dict(current,utc=(t0+1000*u.s).isot),initial,site,'sidereal'))
print('PASS polar refresh north/south, sidereal/stopped, corrected axis and overlay pixels, expired reference')

gate=OperationGate();errors=[]
with gate.hold('workflow'):
    gate.check('same-thread')
    def other():
        try:gate.check('start')
        except CameraError as e:errors.append(e.code)
    t=threading.Thread(target=other);t.start();t.join()
assert errors==['equipment-operation-active'];gate.check('released')

class Camera:
    def __init__(self):self.run=None;self.calls=[]
    def command(self,action,body):
        self.calls.append((action,body));self.run={'id':'frame'+str(len(self.calls))};return dict(id=self.run['id'])
    def snapshot(self):return dict(error=None,run=dict(id=self.run['id'],state='Complete',latestImage='light/test'+str(len(self.calls))+'.fits'))

class Mount:
    def __init__(self):self.commands=[]
    def slew_to(self,target,site,cancel):self.commands.append(dict(target))

camera=Camera();mount=Mount();job=PlateAlignment(CaptureFiles(Path('/no-images')),camera=camera,mount=mount,gate=gate)
solutions=iter([dict(raDegrees=9.,decDegrees=20.),dict(raDegrees=10.,decDegrees=20.)]);job.solve_reserved=lambda *a:next(solutions)
body=dict(requestId='native-centering-fixture-001',target=dict(name='test',raDegrees=10,decDegrees=20,frame='ICRS'),
          settings=dict(camera='fixture',exposure=1),observer=dict(latitude=30,longitude=40,height=0,pressure=0),attempts=3)
job.command('goto',body)
for _ in range(300):
    if job.snapshot()['state']!='solving':break
    time.sleep(.01)
assert job.snapshot()['state']=='complete',job.snapshot()
assert len(job.iterations)==2 and len(mount.commands)==2 and len(camera.calls)==2
assert mount.commands[1]['raDegrees']>10.5,'Correction went in wrong direction'
assert body['settings']==dict(camera='fixture',exposure=1)
assert all(call[1]['settings']['quantity']==1 for call in camera.calls)
print('PASS differential GoTo converges with bounded captures, no Sync, session preserved; exclusive operation lock')

camera=Camera();mount=Mount();job=PlateAlignment(CaptureFiles(Path('/no-images')),camera=camera,mount=mount)
job.solve_reserved=lambda *a:dict(raDegrees=9.,decDegrees=20.)
job.command('goto',dict(body,requestId='nonconverging-goto-fixture'))
for _ in range(300):
    if job.snapshot()['state']!='solving':break
    time.sleep(.01)
assert job.snapshot()['error']=='centering-not-converged' and len(mount.commands)==3 and len(camera.calls)==3
assert job.snapshot()['result'] is not None,'Last measured error was discarded'

class WaitingMount(Mount):
    def slew_to(self,target,site,cancel):
        self.commands.append(target);cancel.wait(2);raise CameraError('cancelled')
camera=Camera();mount=WaitingMount();job=PlateAlignment(CaptureFiles(Path('/no-images')),camera=camera,mount=mount)
job.command('goto',dict(body,requestId='cancel-goto-fixture-001'))
for _ in range(100):
    if mount.commands:break
    time.sleep(.01)
job.command('cancel',dict(requestId='cancel-goto-request-001'))
for _ in range(100):
    if job.snapshot()['state']!='solving':break
    time.sleep(.01)
assert job.snapshot()['error']=='cancelled' and not camera.calls
print('PASS GoTo attempt limit, final measurement preserved, cancellation before capture')

class ExternalCapture:
    def snapshot(self):return dict(error=None,run=None,queueState='Running',live={})
probe=MountController(camera=ExternalCapture());probe.read=lambda:dict(connectedCameras=1)
fail('capture-active',probe.idle_camera)
probe.read=lambda:dict(connectedCameras=0);probe.idle_camera()
probe.camera.run=dict(finished=False);fail('camera-state-unavailable',probe.idle_camera)
probe.camera.run['finished']=True;probe.idle_camera()
print('PASS foreign capture blocks motion; mount-only profile works without camera')

# Marshal the fixed property writes, without connecting to a D-Bus service.
import dbus,dbus.lowlevel
from unittest.mock import patch
set_calls=[]
class Proxy:
    def Set(self,*args,**kwargs):set_calls.append(args)
class Connection:
    def get_object(self,*args,**kwargs):return Proxy()
with patch.object(dbus,'SessionBus',return_value=Connection()):
    bus=MountBus();bus.owner=':1.999';bus.limits(20,85)
for args in set_calls:
    message=dbus.lowlevel.MethodCallMessage(destination=':1.999',path='/KStars/Ekos/Mount',interface='org.freedesktop.DBus.Properties',method='Set')
    message.append(*args);assert str(message.get_signature())=='ssv'
print('PASS limits encode native ssv variants; no D-Bus call sent')

# Fixed native bus fixture; all calls remain in memory.
site=dict(latitude=-30,longitude=40,height=0,pressure=0)
now=Time.now();loc=EarthLocation.from_geodetic(40*u.deg,-30*u.deg)
target=dict(name='meridian',raDegrees=float(now.sidereal_time('apparent',longitude=loc.lon).deg),decDegrees=0,frame='ICRS')
p=sky_position(target,site)
class NativeBus:
    def __init__(self):self.owner=':1.20';self.commands=[];self.enabled=True;self.parked=False;self.point=dict(p);self.failing=False;self.status='1';self.hold=False
    def bind(self):pass
    def mount_contract(self):pass
    def indi(self,method,*a):
        if method=='getDevices':return 'OnStep fixture'
        if method=='getProperties':return 'OnStep fixture.EQUATORIAL_EOD_COORD.RA'
        if a[1]=='CONNECTION':return 'On'
        if a[1]=='TELESCOPE_PARK':return 'On' if self.parked else 'Off'
        return 'On'
    def prop(self,path,interface,name):
        if name in ['ekosStatus','indiStatus']:return '2'
        if name=='status':return '0'
        if name=='canPark':return 'true'
        return {'equatorialCoords':str(self.point['raHoursEOD'])+'\n'+str(self.point['decDegreesEOD']),
                'horizontalCoords':'180\n'+str(self.point['altitude']),'altitudeLimits':'20\n85',
                'slewStatus':self.status,'altitudeLimitsEnabled':str(self.enabled).lower(),'hourAngle':str(self.point['hourAngle'])}[name]
    def mount(self,method,*args):
        self.commands.append((method,args))
        if method=='park' and self.failing:raise CameraError('mount-response-uncertain')
        if method in ['park','unpark']:self.parked=method=='park'
        if method=='slew' and self.hold:self.status='2'
        if method=='abort':self.status='1'
        return 'true'
    def limits(self,minimum,maximum):self.commands.append(('limits',(minimum,maximum)))
bus=NativeBus();native=MountController(bus=bus,gate=gate)
assert native.arm is None;assert native.camera_allowed('OnStep fixture',':1.20')
native.preflight(target,site)
bus.enabled=False;fail('enable-native-altitude-limits',lambda:native.preflight(target,site));bus.enabled=True
bus.parked=True;fail('mount-parked',lambda:native.preflight(target,site));bus.parked=False
fail('observer-clock-mismatch',lambda:native.preflight(target,dict(site,longitude=41.6)))
native.issued_owner=(':1.20','OnStep fixture');bus.owner=':1.21';fail('mount-ownership-lost',lambda:native.preflight(target,site));native.issued_owner=None
native.preflight(target,site)
assert not bus.commands,'Read/arm/preflight moved hardware'
native.worker(target,site,'stale-owner',threading.Event(),(':1.20','OnStep fixture'))
assert native.error=='mount-ownership-lost' and not bus.commands
native.state='idle';native.error=None;assert native.arm is None
native.slew_to(target,site,threading.Event());assert native.issued_owner is None
bus.hold=True;cancel=threading.Event();before=len(bus.commands)
def cancel_when_issued():
    for _ in range(200):
        if len(bus.commands)>before:cancel.set();return
        time.sleep(.01)
t=threading.Thread(target=cancel_when_issued);t.start();fail('cancelled',lambda:native.slew_to(target,site,cancel));t.join()
assert bus.commands[-1][0]=='abort' and native.issued_owner is None;bus.hold=False
native.command('limits',dict(requestId='native-limits-fixture-001',minimum=20,maximum=85))
native.command('park',dict(requestId='native-park-fixture-001'));assert native.snapshot()['state']=='complete'
native.command('unpark',dict(requestId='native-unpark-fixture-001'));assert not bus.parked
bus.failing=True;request=dict(requestId='native-uncertain-park-001');before=len(bus.commands)
fail('mount-response-uncertain',lambda:native.command('park',request))
fail('mount-response-uncertain',lambda:native.command('park',request))
assert len(bus.commands)==before+1,'Ambiguous physical command repeated'
native.command('cancel',dict(requestId='native-cancel-fixture-001'));assert native.issued_owner is None
print('PASS native connected identity, passive reads, direct park/limits/clock gates, stale owner blocked; no hardware')
print('PASS explicit park/unpark/limits fixtures, no repetition after uncertain physical response, scoped stop')

import json,urllib.request,urllib.error
import readonly_api as api
commands=[]
class HTTPMount:
    def snapshot(self):return dict(schemaVersion=1,source='ekos-mount',simulated=False,armed=False)
    def command(self,action,body):commands.append(action);return dict(ok=True)
server=api.ThreadingHTTPServer(('127.0.0.1',0),api.Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
base='http://127.0.0.1:'+str(server.server_port)
def post(action,token):
    request=urllib.request.Request(base+'/pwa/bridge/mount/'+action,data=b'{"requestId":"http-native-mount-test-001"}',
        headers={'Origin':base,'Content-Type':'application/json','X-Astroberry-CSRF':token})
    try:
        with urllib.request.urlopen(request) as r:return r.status
    except urllib.error.HTTPError as e:return e.code
try:
    with patch.object(api,'MOUNT',HTTPMount()):
        with urllib.request.urlopen(base+'/pwa/bridge/mount') as r:snapshot=json.load(r)
        assert not commands and snapshot['armed'] is False
        assert post('arm','invalid')==403 and not commands
        assert post('slew',snapshot['csrf'])==404 and not commands
        assert post('arm',snapshot['csrf'])==200 and commands==['arm']
finally:server.shutdown();server.server_close();thread.join()
print('PASS mount HTTP GET is passive, CSRF required, direct native RPC denied; fixture command only')
