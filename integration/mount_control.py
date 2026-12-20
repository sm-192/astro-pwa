"""Fixed native Ekos Mount slew/abort adapter. No direct Bluetooth or INDI writes."""
from contextlib import nullcontext
import json,math,re,secrets,threading,time,xml.etree.ElementTree as ET
from camera_control import Bus,CameraError,finite,require_real_device

IFACE='org.kde.kstars.Ekos.Mount'
PATH='/KStars/Ekos/Mount'


def vector(raw,count):
    values=[finite(v,-1e6,1e6) for v in raw.splitlines()]
    if len(values)!=count:raise CameraError('mount-data-invalid')
    return values


class MountBus(Bus):
    def prop(self,module,interface,name):
        if module==PATH and interface==IFACE and name in ['equatorialCoords','horizontalCoords','altitudeLimits']:
            # Qt's CLI cannot print QVariant ad values without --literal.
            # Read typed arrays directly, still addressing only the bound owner.
            import dbus
            remaining=3 if self.deadline is None else min(3,self.deadline-time.monotonic())
            if remaining<=.05:raise CameraError('mount-read-unavailable',503)
            try:
                proxy=dbus.SessionBus().get_object(self.owner,PATH,introspect=False)
                value=proxy.Get(IFACE,name,dbus_interface='org.freedesktop.DBus.Properties',timeout=remaining)
                if len(value)!=2:raise ValueError()
                return '\n'.join(str(finite(v,-1e6,1e6)) for v in value)
            except Exception:raise CameraError('mount-read-unavailable',503) from None
        return super().prop(module,interface,name)

    def limits(self,minimum,maximum):
        import dbus
        proxy=dbus.SessionBus().get_object(self.owner,PATH,introspect=False)
        proxy.Set(IFACE,'altitudeLimits',dbus.Array([dbus.Double(minimum),dbus.Double(maximum)],signature='d',variant_level=1),dbus_interface='org.freedesktop.DBus.Properties',timeout=3)
        proxy.Set(IFACE,'altitudeLimitsEnabled',dbus.Boolean(True,variant_level=1),dbus_interface='org.freedesktop.DBus.Properties',timeout=3)

    def mount(self,method,*args):
        if method not in ['slew','abort','park','unpark']:raise CameraError('method-denied')
        return self._run([self.owner,PATH,IFACE+'.'+method,*map(str,args)])

    def mount_contract(self):
        root=ET.fromstring(self._run([self.owner,PATH,'org.freedesktop.DBus.Introspectable.Introspect']))
        for name,signature in [('slew','dd'),('abort','')]:
            if not any(m.get('name')==name and ''.join(a.get('type','') for a in m.findall('arg') if a.get('direction','in')=='in')==signature
                       for i in root.findall('interface') if i.get('name')==IFACE for m in i.findall('method')):
                raise CameraError('mount-contract-unsupported')


def sky_position(target,observer):
    from astropy.coordinates import SkyCoord,FK5,TETE,AltAz,EarthLocation
    from astropy.time import Time
    from astropy.utils import iers
    import astropy.units as u
    iers.conf.auto_download=False;iers.conf.auto_max_age=None
    now=Time.now();site=EarthLocation.from_geodetic(observer['longitude']*u.deg,observer['latitude']*u.deg,observer['height']*u.m)
    frame=FK5(equinox=Time('J2000')) if target['frame']=='J2000' else 'icrs'
    sky=SkyCoord(ra=target['raDegrees']*u.deg,dec=target['decDegrees']*u.deg,frame=frame)
    apparent=sky.transform_to(TETE(obstime=now,location=site))
    horizontal=sky.transform_to(AltAz(obstime=now,location=site,pressure=0*u.hPa))
    return dict(raHoursEOD=float(apparent.ra.hour),decDegreesEOD=float(apparent.dec.deg),
                altitude=float(horizontal.alt.deg),hourAngle=float((now.sidereal_time('apparent',longitude=site.lon).hour-apparent.ra.hour+12)%24-12))


class MountController:
    def __init__(self,bus=None,gate=None,camera=None):
        self.bus=bus or MountBus();self.gate=gate;self.camera=camera;self.lock=threading.RLock()
        self.arm=None;self.requests={};self.state='idle';self.error=None;self.target=None
        self.cancel=threading.Event();self.job=None;self.last=None;self.issued_owner=None

    def camera_allowed(self,name,owner):
        try:
            # A camera-only Ekos train has no usable Mount coordinates. During
            # partial INDI startup validate the actual stationary OnStep instead.
            # This grants no permission to slew or modify that train.
            if self.camera and self.camera.bus.owner==owner and self.camera.bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','indiStatus')=='1':
                from ekos_session import SessionBus
                check=SessionBus();check.bind()
                if check.owner!=owner or self.issued_owner or self.state in ['parking','slewing']:return False
                preview=getattr(self.camera,'focus_preview',None)
                manual=bool(preview and preview==(self.camera.live,self.camera.live_owner)
                            and preview[1][0]==owner and preview[0].active)
                return check.verify_attached_mount(camera=True,preview_focus=manual)==name and not self.issued_owner
            data=self.read()
            return data['device']==name and data['owner']==owner and data['slewStatus'] in [0,1] and not self.issued_owner
        except CameraError:return False

    def capture_allowed(self):
        if self.issued_owner or self.state in ['parking','slewing']:raise CameraError('mount-not-idle')
        if self.arm and self.assert_armed()['slewStatus'] not in [0,1]:raise CameraError('mount-not-idle')

    def read(self):
        with self.lock:
            self.bus.bind()
            if self.bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','ekosStatus')!='2' or self.bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','indiStatus') not in ['2','3']:
                raise CameraError('ekos-not-ready')
            self.bus.mount_contract()
            devices=self.bus.indi('getDevices').splitlines();mounts=[];cameras=[];mount_properties={}
            if len(devices)>32:raise CameraError('inventory-unavailable')
            for name in devices:
                if len(name)>96 or any(ord(c)<32 for c in name):raise CameraError('inventory-unavailable')
                props=self.bus.indi('getProperties',name).splitlines()
                connected=self.bus.indi('getSwitch',name,'CONNECTION','CONNECT')=='On'
                if connected:require_real_device(self.bus,name,props)
                if name+'.EQUATORIAL_EOD_COORD.RA' in props and connected:
                    mounts.append(name);mount_properties[name]=props
                if name+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' in props and connected:cameras.append(name)
            if len(mounts)!=1:raise CameraError('select-one-ekos-mount')
            device=mounts[0]
            props=mount_properties[device]
            if self.bus.prop('/KStars/Ekos/Scheduler','org.kde.kstars.Ekos.Scheduler','status')!='0':raise CameraError('scheduler-not-idle')
            eq=vector(self.bus.prop(PATH,IFACE,'equatorialCoords'),2)
            horizontal=vector(self.bus.prop(PATH,IFACE,'horizontalCoords'),2)
            limits=vector(self.bus.prop(PATH,IFACE,'altitudeLimits'),2)
            if not 0<=eq[0]<24 or abs(eq[1])>90:raise CameraError('mount-data-invalid')
            status=self.bus.prop(PATH,IFACE,'slewStatus')
            if status not in ['0','1','2','3']:raise CameraError('mount-data-invalid')
            parked=self.bus.indi('getSwitch',device,'TELESCOPE_PARK','PARK')
            if parked not in ['On','Off']:raise CameraError('mount-park-state-unknown')
            tracking=self.bus.indi('getSwitch',device,'TELESCOPE_TRACK_STATE','TRACK_ON')
            data=dict(device=device,owner=self.bus.owner,connectedCameras=len(cameras),raHoursEOD=eq[0],decDegreesEOD=eq[1],
                      azimuth=horizontal[0],altitude=horizontal[1],slewStatus=int(status),parked=parked=='On',
                      tracking=True if tracking=='On' else False if tracking=='Off' else None,
                      limits=limits,limitsEnabled=self.bus.prop(PATH,IFACE,'altitudeLimitsEnabled')=='true',
                      hourAngle=finite(self.bus.prop(PATH,IFACE,'hourAngle'),-12,12))
            # Advertised driver actions are not proof of Hall sensors or homing.
            data['home']=dict(goAdvertised=device+'.TELESCOPE_HOME.GO' in props,
                              setAdvertised=device+'.TELESCOPE_HOME.SET' in props,
                              sensorSearchAdvertised=device+'.TELESCOPE_HOME.SEARCH' in props,
                              referenceConfirmed=None,controlEnabled=False)
            if self.arm and self.arm!=dict(owner=self.bus.owner,device=device):self.arm=None
            if self.state=='parking' and data['parked'] and data['slewStatus'] in [0,1]:self.state='complete';self.issued_owner=None
            self.last=data;return data

    def snapshot(self):
        try:data=self.read();error=self.error
        except Exception as e:self.arm=None;data=None;error=e.code if isinstance(e,CameraError) else 'mount-unavailable'
        return dict(schemaVersion=1,source='ekos-mount',simulated=False,ready=data is not None,
                    armed=bool(data),mount=data,state=self.state,error=error,
                    commandUnconfirmed=self.issued_owner is not None,
                    job=self.job,target=self.target,transport='Ekos/INDI; Bluetooth managed by the existing driver')

    def assert_armed(self):
        data=self.read()
        if self.issued_owner and self.issued_owner!=(data['owner'],data['device']):raise CameraError('mount-ownership-lost')
        return data

    def preflight(self,target,observer):
        from polar_alignment import site_values
        data=self.assert_armed();site=site_values(observer);point=sky_position(target,site)
        if self.state=='parking':raise CameraError('mount-not-idle')
        if data['parked']:raise CameraError('mount-parked')
        if data['slewStatus'] in [2,3]:raise CameraError('mount-not-idle')
        if not data['limitsEnabled']:raise CameraError('enable-native-altitude-limits')
        low=max(15,data['limits'][0]);high=min(85,data['limits'][1])
        if not low<=point['altitude']<=high or abs(point['hourAngle'])>5:raise CameraError('target-outside-limits')
        # Compare observer/time against KStars at the actual mount coordinates.
        from astropy.coordinates import SkyCoord,TETE,AltAz,EarthLocation
        from astropy.time import Time
        import astropy.units as u
        loc=EarthLocation.from_geodetic(site['longitude']*u.deg,site['latitude']*u.deg,site['height']*u.m);now=Time.now()
        current=SkyCoord(ra=data['raHoursEOD']*15*u.deg,dec=data['decDegreesEOD']*u.deg,frame=TETE(obstime=now,location=loc))
        altitude=current.transform_to(AltAz(obstime=now,location=loc,pressure=0*u.hPa)).alt.deg
        ha=(now.sidereal_time('apparent',longitude=loc.lon).hour-data['raHoursEOD']+12)%24-12
        if abs(altitude-data['altitude'])>1 or abs((ha-data['hourAngle']+12)%24-12)>.1:raise CameraError('observer-clock-mismatch')
        return data,point

    def idle_camera(self):
        if self.camera:
            if self.read()['connectedCameras']==0:
                run=getattr(self.camera,'run',None)
                if run and not run.get('finished') or getattr(self.camera,'live',None):raise CameraError('camera-state-unavailable')
                return
            c=self.camera.snapshot()
            if c.get('error') or c.get('live',{}).get('active') or c.get('pendingCommand'):
                raise CameraError('camera-state-unavailable')
            if c.get('queueState') not in ['Invalid','Idle','Complete','Aborted','Error']:raise CameraError('capture-active')
            if c.get('run') and c['run']['state'] not in ['Idle','Complete','Aborted','Error']:raise CameraError('capture-active')

    def stop_owned(self):
        with self.lock:
            if self.issued_owner is None:return
            owner,device=self.issued_owner;self.bus.bind()
            if self.bus.owner!=owner or self.bus.indi('getSwitch',device,'CONNECTION','CONNECT')!='On':raise CameraError('mount-ownership-lost')
            connected=[]
            for name in self.bus.indi('getDevices').splitlines():
                if name+'.EQUATORIAL_EOD_COORD.RA' in self.bus.indi('getProperties',name).splitlines() and self.bus.indi('getSwitch',name,'CONNECTION','CONNECT')=='On':connected.append(name)
            if connected!=[device]:raise CameraError('mount-ownership-lost')
            if self.bus.mount('abort')!='true':raise CameraError('mount-stop-unconfirmed')
            self.issued_owner=None

    def slew_to(self,target,observer,cancel):
        if self.gate:self.gate.check('slew')
        self.idle_camera();data,point=self.preflight(target,observer)
        if cancel.is_set():raise CameraError('cancelled')
        with self.lock:
            self.issued_owner=(data['owner'],data['device'])
            if self.bus.mount('slew',point['raHoursEOD'],point['decDegreesEOD'])!='true':raise CameraError('mount-command-unconfirmed')
        deadline=time.monotonic()+180;settled=0
        from astropy.coordinates import SkyCoord
        import astropy.units as u
        desired=SkyCoord(ra=point['raHoursEOD']*15*u.deg,dec=point['decDegreesEOD']*u.deg)
        while True:
            if cancel.is_set() or time.monotonic()>deadline:
                self.stop_owned();raise CameraError('cancelled' if cancel.is_set() else 'slew-timeout')
            current=self.assert_armed()
            if (current['owner'],current['device'])!=self.issued_owner:raise CameraError('mount-ownership-lost')
            if current['slewStatus']==3:raise CameraError('mount-alert')
            actual=SkyCoord(ra=current['raHoursEOD']*15*u.deg,dec=current['decDegreesEOD']*u.deg)
            settled=settled+1 if current['slewStatus']==1 and desired.separation(actual).deg<.1 else 0
            if settled>=3:self.issued_owner=None;return current
            cancel.wait(.7)

    def command(self,action,body):
        if action not in ['arm','release','limits','park','unpark','goto','cancel']:raise CameraError('action-denied',404)
        if not isinstance(body,dict) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',str(body.get('requestId',''))):raise CameraError('invalid-request',400)
        with self.lock:
            key=body['requestId'];signature=json.dumps([action,body],sort_keys=True)
            if key in self.requests:
                previous,result=self.requests[key]
                if previous!=signature:raise CameraError('request-id-reused')
                if 'error' in result:raise CameraError(result['error'],result['status'])
                return result
            self.requests[key]=signature,dict(error='mount-command-unconfirmed',status=409)
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            try:result=self._command(action,body)
            except Exception as error:
                code=getattr(error,'code','mount-response-uncertain');status=getattr(error,'status',503)
                self.requests[key]=signature,dict(error=code,status=status)
                raise
            self.requests[key]=signature,result
            return result

    def _command(self,action,body):
        if action=='cancel':
            self.cancel.set()
            if self.state!='slewing' and self.issued_owner:self.stop_owned();self.state='error';self.error='cancelled'
            result=dict(ok=True)
        elif self.issued_owner or self.state in ['slewing','parking']:raise CameraError('mount-operation-active')
        elif action=='arm':
            if self.gate:self.gate.check(action)
            data=self.read()
            if data['slewStatus'] in [2,3]:raise CameraError('mount-not-idle')
            self.arm=dict(owner=data['owner'],device=data['device']);self.error=None;result=dict(ok=True)
        elif action=='release':
            if self.gate:self.gate.check(action)
            self.arm=None;result=dict(ok=True)
        elif action=='limits':
            if self.gate:self.gate.check(action)
            data=self.assert_armed()
            if data['slewStatus'] in [2,3]:raise CameraError('mount-not-idle')
            try:low=finite(body.get('minimum'),15,75);high=finite(body.get('maximum'),low+5,85)
            except (ValueError,TypeError):raise CameraError('invalid-limits',400) from None
            try:self.bus.limits(low,high)
            except Exception:raise CameraError('mount-response-uncertain') from None
            result=dict(ok=True)
        elif action in ['park','unpark']:
            if self.gate:self.gate.check(action)
            self.idle_camera();data=self.assert_armed()
            if data['slewStatus'] in [2,3]:raise CameraError('mount-not-idle')
            if self.bus.prop(PATH,IFACE,'canPark')!='true':raise CameraError('mount-park-unsupported')
            self.issued_owner=(data['owner'],data['device'])
            if self.bus.mount(action)!='true':raise CameraError('mount-command-unconfirmed')
            if action=='park':self.state='parking'
            else:self.issued_owner=None;self.state='idle'
            result=dict(ok=True,accepted=True)
        else:
            from plate_alignment import target_values
            from polar_alignment import site_values
            target=target_values(body.get('target'));site=site_values(body.get('observer'))
            if target is None:raise CameraError('invalid-target',400)
            current=self.read();binding=(current['owner'],current['device'])
            self.cancel=threading.Event();self.target=target;self.job=secrets.token_hex(12);self.state='slewing';self.error=None
            threading.Thread(target=self.worker,args=(target,site,self.job,self.cancel,binding),daemon=True).start();result=dict(ok=True,accepted=True,id=self.job)
        return result

    def worker(self,target,site,job,cancel,binding=None):
        try:
            with self.gate.hold(job) if self.gate else nullcontext():
                current=self.read()
                if binding is not None and binding!=(current['owner'],current['device']):raise CameraError('mount-ownership-lost')
                self.slew_to(target,site,cancel)
            self.state='complete'
        except Exception as e:self.state='error';self.error=e.code if isinstance(e,CameraError) else 'mount-operation-failed'
