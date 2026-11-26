"""Explicit native profile connection; existing local profiles, no database writes."""
from pathlib import Path
from contextlib import closing
import hashlib,json,re,secrets,socket,sqlite3,threading,time,xml.etree.ElementTree as ET
from camera_control import Bus,CameraError


def is_simulator(value):
    return bool(re.search(r'simulator|simulador',str(value),re.I))


def profiles(db=None):
    path=Path(db or Path.home()/'.local/share/kstars/userdb.sqlite')
    if not path.is_file():raise CameraError('profiles-unavailable',503)
    result=[]
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        for row in connection.execute('SELECT id,name,host,autoconnect,remotedrivers,scripts FROM profile ORDER BY name'):
            ident,name,host,auto,remote,scripts=row
            drivers=[dict(label=d[0],role=d[1]) for d in connection.execute('SELECT label,role FROM driver WHERE profile=?',(ident,))]
            reason=None
            if not drivers:reason='profile-empty'
            elif is_simulator(name) or any(is_simulator(d['label']) for d in drivers):reason='simulator-not-allowed'
            elif host not in [None,'','localhost','127.0.0.1']:reason='remote-profile-not-supported'
            elif remote and remote!='NULL':reason='remote-drivers-not-supported'
            elif scripts and scripts!='NULL':reason='profile-scripts-not-supported'
            elif len(name)>96 or any(ord(c)<32 for c in name):reason='invalid-profile'
            result.append(dict(name=name,drivers=drivers,eligible=reason is None,reason=reason,autoconnect=bool(auto)))
    return result


class SessionBus(Bus):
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
            return dict(schemaVersion=1,source='ekos-session',realOnly=True,profiles=records,ekosStatus=e,indiStatus=i,
                        state=self.state,error=error,selectedProfile=self.selected,owned=bool(self.owned and self.bus.owner==self.owned),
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
                    if self.camera.arm or self.mount.arm or self.mount.issued_owner:raise CameraError('disable-equipment-first')
                    if action=='start':
                        record=next((p for p in self.profile_reader() if p['name']==body.get('profile')),None)
                        if not record or not record['eligible']:raise CameraError(record['reason'] if record else 'invalid-profile')
                        if e!=0:raise CameraError('ekos-already-active')
                        if self.port_busy():raise CameraError('indi-server-already-running')
                        if record['name'] not in self.bus.manager('getProfiles').splitlines():raise CameraError('profile-not-loaded')
                        if self.bus.manager('setProfile',record['name'])!='true':raise CameraError('profile-selection-failed')
                        self.owned=self.bus.owner;self.selected=record['name'];self.error=None;self.state='connecting';self.cancel.clear()
                        self.bus.manager('start')
                        threading.Thread(target=self.wait_ready,args=(self.owned,not record['autoconnect']),daemon=True).start()
                    else:
                        if self.owned!=self.bus.owner:raise CameraError('session-not-owned')
                        if e not in [0,2]:raise CameraError('session-state-unavailable')
                        if action=='connect':
                            if e!=2:raise CameraError('ekos-not-ready')
                            self.error=None;self.state='connecting';self.cancel.clear()
                            self.bus.manager('connectDevices')
                            threading.Thread(target=self.wait_ready,args=(self.owned,False),daemon=True).start()
                        else:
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
    def wait_ready(self,owner,connect):
        try:
            with self.lock:pass # Wait until start() has released the command's gate.
            with self.gate.hold('session-connect'):
                deadline=time.monotonic()+60;sent=False
                while time.monotonic()<deadline:
                    if self.cancel.is_set():raise CameraError('session-wait-cancelled')
                    with self.lock:
                        e,i=self.status()
                        if self.bus.owner!=owner:raise CameraError('session-ownership-lost')
                        if e==2 and connect and not sent:self.bus.manager('connectDevices');sent=True
                        if e==2 and i==2:self.state='connected';return
                        if e==2 and i==3:self.state='partial';self.error='some-devices-not-connected';return
                        if e==3:raise CameraError('ekos-start-failed')
                    time.sleep(1)
                raise CameraError('equipment-connection-timeout')
        except Exception as ex:
            with self.lock:self.error=getattr(ex,'code','session-response-uncertain');self.state='error'
