"""Explicit native profile connection; existing local profiles, no database writes."""
from pathlib import Path
from contextlib import closing
from functools import lru_cache
import hashlib,json,re,secrets,socket,sqlite3,threading,time,xml.etree.ElementTree as ET
from camera_control import Bus,CameraError


def is_simulator(value):
    return bool(re.search(r'simulator|simulador',str(value),re.I))


@lru_cache(maxsize=32)
def driver_executables(labels):
    found=set()
    for path in Path('/usr/share/indi').glob('*.xml'):
        try:
            for device in ET.parse(path).getroot().iter('device'):
                if device.get('label') in labels:
                    value=device.findtext('driver','').strip()
                    if re.fullmatch(r'indi_[A-Za-z0-9_]+',value):found.add(value)
        except (ET.ParseError,OSError):continue
    return sorted(found)


def profiles(db=None):
    path=Path(db or Path.home()/'.local/share/kstars/userdb.sqlite')
    if not path.is_file():raise CameraError('profiles-unavailable',503)
    result=[]
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        for row in connection.execute('SELECT id,name,host,autoconnect,remotedrivers,scripts,port FROM profile ORDER BY name'):
            ident,name,host,auto,remote,scripts,port=row
            drivers=[dict(label=d[0],role=d[1]) for d in connection.execute('SELECT label,role FROM driver WHERE profile=?',(ident,))]
            # This mode only attaches Ekos to an already connected shared mount.
            # No connectDevices, accessory initialization or implicit tracking.
            attach_only=(sum(d['role']=='Telescopes' and d['label']=='LX200 OnStep' for d in drivers)==1
                         and sum(d['role'] in ['CCD','CCDs'] for d in drivers)<=1
                         and all(d['role'] in ['CCD','CCDs'] or
                                 (d['role']=='Telescopes' and d['label']=='LX200 OnStep') or
                                 (d['role']=='Auxiliary' and d['label'] in ['GPSD','SkySafari']) for d in drivers))
            reason=None
            if not drivers:reason='profile-empty'
            elif is_simulator(name) or any(is_simulator(d['label']) for d in drivers):reason='simulator-not-allowed'
            elif host not in [None,'','localhost','127.0.0.1']:reason='remote-profile-not-supported'
            elif remote and remote!='NULL':reason='remote-drivers-not-supported'
            elif scripts and scripts!='NULL':reason='profile-scripts-not-supported'
            elif host and (port!=7624 or auto or not attach_only and any(d['role'] not in ['CCD','CCDs'] for d in drivers)):reason='shared-profile-not-camera-only'
            elif len(name)>96 or any(ord(c)<32 for c in name):reason='invalid-profile'
            result.append(dict(name=name,drivers=drivers,eligible=reason is None,reason=reason,autoconnect=bool(auto),
                               serverMode='existing' if host else 'managed',attachOnly=bool(host and attach_only),
                               executables=driver_executables(tuple(d['label'] for d in drivers)) if host else []))
    return result


class SessionBus(Bus):
    def current_profile(self):
        root='/KStars/Ekos/OpticalTrain'
        nodes=ET.fromstring(self._run([self.owner,root,'org.freedesktop.DBus.Introspectable.Introspect'])).findall('node')
        ids=[node.get('name','') for node in nodes]
        if not 1<=len(ids)<=32 or any(not re.fullmatch('[0-9]+',n) for n in ids):
            return None
        db=Path.home()/'.local/share/kstars/userdb.sqlite'
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            names={c.execute('SELECT p.name FROM opticaltrains t JOIN profile p ON t.profile=p.id WHERE t.id=?',(i,)).fetchone() for i in ids}
        return next(iter(names))[0] if len(names)==1 and None not in names else None

    def verify_attached_mount(self,camera=False,preview_focus=False):
        from camera_control import require_real_device
        matches=[]
        devices=self.indi('getDevices').splitlines()
        if len(devices)>32:raise CameraError('inventory-unavailable')
        for name in devices:
            props=self.indi('getProperties',name).splitlines()
            if name+'.EQUATORIAL_EOD_COORD.RA' not in props:continue
            if self.indi('getSwitch',name,'CONNECTION','CONNECT')!='On':continue
            if require_real_device(self,name,props)!='indi_lx200_OnStep':raise CameraError('unsupported-shared-mount')
            groups=['EQUATORIAL_EOD_COORD','TELESCOPE_PARK','TELESCOPE_HOME']
            if camera:
                groups+=['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE','ABS_FOCUS_POSITION','ABS_ROTATOR_ANGLE']
                if not all(any(p.startswith(name+'.'+g+'.') for p in props) for g in ['TELESCOPE_PARK','TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE']):
                    raise CameraError('mount-operation-active')
            for group in groups:
                if any(p.startswith(name+'.'+group+'.') for p in props):
                    value=self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.getPropertyState',name,group])
                    if value not in ['Idle','Ok'] and not (preview_focus and group=='ABS_FOCUS_POSITION' and value=='Busy'):
                        raise CameraError('mount-operation-active')
            if self.indi('getSwitch',name,'TELESCOPE_TRACK_STATE','TRACK_ON')!='Off':raise CameraError('mount-tracking-active')
            for group,element in [('TELESCOPE_MOTION_NS','MOTION_NORTH'),('TELESCOPE_MOTION_NS','MOTION_SOUTH'),
                                  ('TELESCOPE_MOTION_WE','MOTION_WEST'),('TELESCOPE_MOTION_WE','MOTION_EAST')]:
                if self.indi('getSwitch',name,group,element)!='Off':raise CameraError('mount-operation-active')
            matches.append(name)
        if len(matches)!=1:raise CameraError('connect-one-shared-mount-first')
        return matches[0]

    def active_camera_record(self,records):
        # Resolve the live train ID, never the currently highlighted dropdown.
        root='/KStars/Ekos/OpticalTrain'
        children=ET.fromstring(self._run([self.owner,root,'org.freedesktop.DBus.Introspectable.Introspect'])).findall('node')
        ids=[node.get('name','') for node in children]
        if not 1<=len(ids)<=32 or any(not re.fullmatch('[0-9]+',n) for n in ids):
            raise CameraError('capture-train-unavailable')
        db=Path.home()/'.local/share/kstars/userdb.sqlite'
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            if len(ids)!=1:
                trains=c.execute('SELECT id FROM opticaltrains WHERE profile=(SELECT profile FROM opticaltrains WHERE id=?)',(ids[0],)).fetchall()
                if {str(t[0]) for t in trains}!=set(ids):raise CameraError('capture-train-unavailable')
            pref=c.execute('SELECT settings FROM profilesettings WHERE profile=(SELECT profile FROM opticaltrains WHERE id=?)',(ids[0],)).fetchone()
            ident=str(json.loads(pref[0]).get('0')) if pref else ''
            if ident not in ids:raise CameraError('capture-train-unavailable')
            row=c.execute('SELECT p.name,t.name,t.camera,t.mount,t.focuser,t.rotator,t.filterwheel,t.dustcap,t.lightbox,s.settings FROM opticaltrains t JOIN profile p ON p.id=t.profile JOIN profilesettings s ON s.profile=p.id WHERE t.id=?',(ident,)).fetchone()
        if not row or str(json.loads(row[-1]).get('0'))!=ident or not row[2] or row[2]=='--':
            raise CameraError('capture-train-unavailable')
        record=next((p for p in records if p['name']==row[0] and p['eligible'] and p['serverMode']=='existing'),None)
        if not record:raise CameraError('invalid-profile')
        live=[self.prop(root+'/'+ident,'org.kde.kstars.Ekos.OpticalTrain',k)
              for k in ['name','camera','mount','focuser','rotator','filterWheel','dustCap','lightBox']]
        if tuple(live)!=row[1:9]:raise CameraError('capture-train-unavailable')
        allowed=[None,'','--']
        if record['attachOnly']:allowed.append(self.verify_attached_mount(camera=True))
        if any(v not in allowed for v in row[3:6]) or any(v not in [None,'','--'] for v in row[6:9]):
            raise CameraError('camera-only-train-required')
        labels=tuple(d['label'] for d in record['drivers'] if d['role'] in ['CCD','CCDs'])
        if len(labels)!=1:raise CameraError('select-one-camera')
        return dict(record,executables=driver_executables(labels),expectedCamera=row[2],trainId=ident)

    def connect_camera(self,record):
        from camera_control import require_real_device
        matches=[]
        for name in self.indi('getDevices').splitlines():
            props=self.indi('getProperties',name).splitlines()
            binary=require_real_device(self,name,props)
            if binary in record['executables'] and binary not in ['indi_lx200_OnStep','indi_gpsd','indi_skysafari']:matches.append(name)
        if len(matches)!=1:raise CameraError('select-one-camera')
        name=matches[0]
        if record.get('expectedCamera',name)!=name:raise CameraError('select-one-camera')
        self.selected_camera=name
        if self.indi('getSwitch',name,'CONNECTION','CONNECT')!='On':
            for method,args in [('setSwitch',(name,'CONNECTION','CONNECT','On')),('sendProperty',(name,'CONNECTION'))]:
                if self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*args])!='true':raise CameraError('camera-connection-failed')
    def initialize_camera(self,record):
        name=getattr(self,'selected_camera',None)
        # Initialize only after INDI is ready: Capture is registered asynchronously.
        # A shared train needs a fresh identity and accessory check.
        # This creates the Capture widget, never a capture or focus operation.
        db=Path.home()/'.local/share/kstars/userdb.sqlite'
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            row=c.execute('SELECT p.id,s.settings FROM profile p JOIN profilesettings s ON s.profile=p.id WHERE p.name=?',(record['name'],)).fetchone()
            if not row:raise CameraError('capture-train-unavailable')
            train_id=json.loads(row[1]).get('0')
            train=c.execute('SELECT name,camera,mount,focuser,rotator,filterwheel,dustcap,lightbox FROM opticaltrains WHERE id=? AND profile=?',(train_id,row[0])).fetchone()
        if not train or train[1]!=name:raise CameraError('capture-train-unavailable')
        if record.get('trainId'):
            active=self.active_camera_record(profiles())
            if active['trainId']!=record['trainId'] or active['expectedCamera']!=name or str(train_id)!=record['trainId']:
                raise CameraError('capture-train-unavailable')
        elif any(v not in [None,'','--'] for v in train[2:]):raise CameraError('camera-only-train-required')
        position=self._run([self.owner,'/KStars/Ekos/Capture','org.kde.kstars.Ekos.Capture.findCameraPosition',train[0],'true'])
        if position!='0':raise CameraError('capture-train-unavailable')
    def manager(self,method,*args):
        if method not in ['getProfiles','setProfile','start','connectDevices','disconnectDevices','stop']:raise CameraError('method-denied')
        return self._run([self.owner,'/KStars/Ekos','org.kde.kstars.Ekos.'+method,*map(str,args)])
    def contract(self):
        root=ET.fromstring(self._run([self.owner,'/KStars/Ekos','org.freedesktop.DBus.Introspectable.Introspect']))
        for name,signature in [('getProfiles',''),('setProfile','s'),('start',''),('connectDevices',''),('disconnectDevices',''),('stop','')]:
            if not any(m.get('name')==name and ''.join(a.get('type','') for a in m.findall('arg') if a.get('direction','in')=='in')==signature
                       for i in root.findall('interface') if i.get('name')=='org.kde.kstars.Ekos' for m in i.findall('method')):
                raise CameraError('session-contract-unsupported')


def server_busy():
    try:
        with socket.create_connection(('127.0.0.1',7624),timeout=.4):return True
    except OSError:return False


class EkosSession:
    def __init__(self,gate,camera,mount,bus=None,profile_reader=profiles,port_busy=server_busy):
        self.gate,self.camera,self.mount=gate,camera,mount;self.bus=bus or SessionBus()
        self.profile_reader,self.port_busy=profile_reader,port_busy
        self.lock=threading.Lock();self.requests={};self.state='idle';self.error=None;self.selected=None;self.owned=None
        self.cancel=threading.Event()
        self.record=None
    def status(self):
        self.bus.bind()
        e=self.bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','ekosStatus')
        i=self.bus.prop('/KStars/Ekos','org.kde.kstars.Ekos','indiStatus')
        return int(e),int(i)
    def snapshot(self):
        with self.lock:
            try:records=self.profile_reader();e,i=self.status();error=self.error
            except Exception as ex:records=[];e=i=None;error=getattr(ex,'code','session-unavailable')
            if self.state=='partial' and self.owned==self.bus.owner and e==2 and i==2:
                self.state='connected';self.error=error=None
            current=None
            if e==2 and hasattr(self.bus,'current_profile'):
                try:current=self.bus.current_profile()
                except Exception:pass
            return dict(schemaVersion=1,source='ekos-session',realOnly=True,profiles=records,ekosStatus=e,indiStatus=i,
                        state=self.state,error=error,selectedProfile=current or self.selected,owned=bool(self.owned and self.bus.owner==self.owned),
                        sharedServer=bool(self.record and self.record.get('serverMode')=='existing'),
                        attachOnly=bool(self.record and self.record.get('attachOnly')),
                        serverConflict=bool(e==0 and self.port_busy()))
    def command(self,action,body):
        if action not in ['start','connect','disconnect','stop','cancel']:raise CameraError('action-denied',404)
        if not isinstance(body,dict) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',str(body.get('requestId',''))):raise CameraError('invalid-request',400)
        with self.lock:
            key=body['requestId'];fingerprint=json.dumps([action,body],sort_keys=True)
            if key in self.requests:
                previous,response=self.requests[key]
                if previous!=fingerprint:raise CameraError('request-id-reused')
                if 'error' in response:raise CameraError(response['error'],response['status'])
                return response
            self.requests[key]=fingerprint,dict(error='session-response-uncertain',status=409)
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            try:
                if action=='cancel':
                    self.cancel.set();response=dict(ok=True);self.requests[key]=fingerprint,response;return response
                if self.state=='connecting':raise CameraError('session-busy')
                with self.gate.hold('session-command'):
                    self.bus.bind();self.bus.contract();e,i=self.status()
                    if self.mount.issued_owner:raise CameraError('disable-equipment-first')
                    if action=='connect' and 'cameraOnly' in body:
                        if body['cameraOnly'] is not True or set(body)!={'requestId','cameraOnly'}:raise CameraError('invalid-request',400)
                        if e!=2 or i not in [1,2,3]:raise CameraError('ekos-not-ready')
                        if self.camera.arm or self.camera.live or self.camera.pending or self.camera.run and not self.camera.run.get('finished'):
                            raise CameraError('equipment-operation-active')
                        if self.bus.prop('/KStars/Ekos/Scheduler','org.kde.kstars.Ekos.Scheduler','status')!='0':
                            raise CameraError('scheduler-not-idle')
                        record=self.bus.active_camera_record(self.profile_reader())
                        self.bus.connect_camera(record)
                        self.error=None;self.state='connecting';self.cancel.clear()
                        threading.Thread(target=self.wait_camera,args=(self.bus.owner,record),daemon=True).start()
                        response=dict(ok=True,accepted=True)
                        self.requests[key]=fingerprint,response;return response
                    if (self.camera.arm or self.mount.arm) and not (action=='start' and e==2 and not self.mount.arm and
                            not self.camera.live and not self.camera.pending and (not self.camera.run or self.camera.run.get('finished'))):
                        raise CameraError('disable-equipment-first')
                    if action=='start':
                        record=next((p for p in self.profile_reader() if p['name']==body.get('profile')),None)
                        if not record or not record['eligible']:raise CameraError(record['reason'] if record else 'invalid-profile')
                        if e==2 and record.get('attachOnly'):
                            # Explicit read-only adoption after bridge restart; do not
                            # select a different profile or claim to have started Ekos.
                            self.bus.verify_attached_mount()
                            if self.camera.arm and self.camera.arm['owner']!=self.bus.owner:raise CameraError('session-ownership-lost')
                            self.owned=self.bus.owner;self.record=record;self.selected=None
                            self.state='attached';self.error=None
                            response=dict(ok=True,accepted=True,attachedExisting=True)
                            self.requests[key]=fingerprint,response;return response
                        if e!=0:raise CameraError('ekos-already-active')
                        if self.port_busy() and record.get('serverMode')!='existing':raise CameraError('indi-server-already-running')
                        if not self.port_busy() and record.get('serverMode')=='existing':raise CameraError('indi-server-unavailable')
                        if record['name'] not in self.bus.manager('getProfiles').splitlines():raise CameraError('profile-not-loaded')
                        if self.bus.manager('setProfile',record['name'])!='true':raise CameraError('profile-selection-failed')
                        self.owned=self.bus.owner;self.selected=record['name'];self.record=record;self.error=None;self.state='connecting';self.cancel.clear()
                        self.bus.manager('start')
                        threading.Thread(target=self.wait_ready,args=(self.owned,not record['autoconnect']),daemon=True).start()
                    else:
                        if self.owned!=self.bus.owner:raise CameraError('session-not-owned')
                        if e not in [0,2]:raise CameraError('session-state-unavailable')
                        if action=='connect':
                            if self.record and self.record.get('attachOnly'):raise CameraError('shared-profile-attach-only')
                            if e!=2:raise CameraError('ekos-not-ready')
                            self.error=None;self.state='connecting';self.cancel.clear()
                            if self.record and self.record.get('serverMode')=='existing':self.bus.connect_camera(self.record)
                            else:self.bus.manager('connectDevices')
                            threading.Thread(target=self.wait_ready,args=(self.owned,False),daemon=True).start()
                        else:
                            if self.record and self.record.get('serverMode')=='existing':raise CameraError('shared-server-stop-not-supported')
                            if e==2:
                                # Do not disconnect active/unknown captures or an unparked mount.
                                names=self.bus.indi('getDevices').splitlines()
                                has_ccd=any(n+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' in self.bus.indi('getProperties',n).splitlines() for n in names)
                                if has_ccd:
                                    try:
                                        self.camera.bus.bind();state=self.camera.queue_state()
                                        if state not in ['Invalid','Idle','Complete','Aborted','Error']:raise CameraError('capture-active')
                                    except CameraError:raise CameraError('capture-state-unavailable') from None
                                elif self.camera.run and not self.camera.run.get('finished'):raise CameraError('capture-state-unavailable')
                                m=self.mount.snapshot()
                                has_mount=any(n+'.EQUATORIAL_EOD_COORD.RA' in self.bus.indi('getProperties',n).splitlines() for n in names)
                                if has_mount and not m['ready']:raise CameraError('mount-state-unavailable')
                                if m['ready'] and not m['mount']['parked']:raise CameraError('park-mount-first')
                            self.bus.manager('disconnectDevices')
                            self.state='disconnected';self.error=None
                            if action=='stop':self.bus.manager('stop');self.owned=None;self.state='idle'
                    response=dict(ok=True,accepted=True)
            except Exception as ex:
                code=getattr(ex,'code','session-response-uncertain');self.requests[key]=fingerprint,dict(error=code,status=getattr(ex,'status',409))
                if self.state=='connecting':self.state='error';self.error=code
                raise
            self.requests[key]=fingerprint,response;return response
    def wait_camera(self,owner,record):
        # Connect only the selected CCD. Never adopt an external session,
        # change its profile, or issue a global INDI connection command.
        try:
            with self.lock:pass
            with self.gate.hold('session-connect'):
                deadline=time.monotonic()+60
                name=record['expectedCamera']
                while time.monotonic()<deadline:
                    if self.cancel.wait(.2):raise CameraError('session-wait-cancelled')
                    with self.lock:
                        e,i=self.status()
                        if e!=2 or self.bus.owner!=owner:raise CameraError('session-ownership-lost')
                        if self.bus.indi('getSwitch',name,'CONNECTION','CONNECT')!='On' or name+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' not in self.bus.indi('getProperties',name).splitlines():continue
                        try:
                            with self.camera.lock:
                                self.bus.initialize_camera(record)
                                self.camera.ready(name)
                                if self.camera.bus.owner!=owner:raise CameraError('session-ownership-lost')
                        except CameraError as error:
                            if error.code in ['capture-train-unavailable','select-ekos-camera','ekos-unavailable']:continue
                            raise
                        self.state='connected' if i==2 else 'partial';self.error=None;return
                raise CameraError('equipment-connection-timeout')
        except Exception as ex:
            with self.lock:self.error=getattr(ex,'code','session-response-uncertain');self.state='error'

    def wait_ready(self,owner,connect):
        try:
            with self.lock:pass # Wait until start() has released the command's gate.
            with self.gate.hold('session-connect'):
                deadline=time.monotonic()+60
                sent=bool(not connect and self.record and self.record.get('serverMode')=='existing'
                          and not self.record.get('attachOnly') and getattr(self.bus,'selected_camera',None))
                while time.monotonic()<deadline:
                    if self.cancel.is_set():raise CameraError('session-wait-cancelled')
                    with self.lock:
                        e,i=self.status()
                        if self.bus.owner!=owner:raise CameraError('session-ownership-lost')
                        if e==2 and self.record and self.record.get('attachOnly'):
                            try:self.bus.verify_attached_mount()
                            except CameraError as error:
                                if error.code not in ['connect-one-shared-mount-first','ekos-response-uncertain','ekos-unavailable']:raise
                            else:self.state='attached';self.error=None;return
                        if e==2 and connect and not sent and not (self.record and self.record.get('attachOnly')):
                            if self.record and self.record.get('serverMode')=='existing':self.bus.connect_camera(self.record)
                            else:self.bus.manager('connectDevices')
                            sent=True
                        if e==2 and i==2 and not (self.record and self.record.get('attachOnly')):
                            if self.record and self.record.get('serverMode')=='existing':self.bus.initialize_camera(self.record)
                            self.state='connected';return
                        if e==2 and i in [1,3] and sent and self.record and self.record.get('serverMode')=='existing' and not self.record.get('attachOnly'):
                            # Per-camera connection never connects shared motors/GPS.
                            # Verify the actual selected device instead of waiting
                            # for every device in the shared server to become ready.
                            try:
                                name=self.bus.selected_camera
                                if self.bus.indi('getSwitch',name,'CONNECTION','CONNECT')!='On' or name+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' not in self.bus.indi('getProperties',name).splitlines():
                                    raise CameraError('camera-connection-pending')
                                self.bus.initialize_camera(self.record)
                                self.camera.ready(name)
                            except CameraError as error:
                                if error.code not in ['camera-connection-pending','capture-train-unavailable','select-ekos-camera','ekos-unavailable','ekos-response-uncertain']:raise
                                self.cancel.wait(.2);continue
                            if self.camera.bus.owner!=owner:raise CameraError('session-ownership-lost')
                            self.state='partial';self.error=None;return
                        if e==2 and i==3 and not (self.record and self.record.get('attachOnly')):self.state='partial';self.error='some-devices-not-connected';return
                        if e==3:raise CameraError('ekos-start-failed')
                    time.sleep(1)
                raise CameraError('equipment-connection-timeout')
        except Exception as ex:
            with self.lock:self.error=getattr(ex,'code','session-response-uncertain');self.state='error'
