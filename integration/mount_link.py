"""Explicit ONSTEPX transport and bounded bench motion through the existing INDI driver."""
import hashlib,json,re,secrets,socket,threading,time,xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
from camera_control import CameraError
from power.indi import inventory
from power.client import shutting_down

SOCKET='/run/astro-mount-link/control.sock'

def bluetooth(action,data=None):
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
            connection.settimeout(40 if action!='status' else 4);connection.connect(SOCKET)
            connection.sendall(json.dumps(dict(action=action,data=data or {})).encode()+b'\n')
            raw=b''
            while not raw.endswith(b'\n'):
                chunk=connection.recv(4096)
                if not chunk or len(raw)+len(chunk)>65536:raise ValueError()
                raw+=chunk
        value=json.loads(raw)
        if value.get('error'):raise CameraError(value['error'],503)
        return value
    except CameraError:raise
    except Exception:raise CameraError('bluetooth-unavailable',503) from None

class NativeMount:
    def __init__(self,lease=None,activate=None):self.name=None;self.rates=[];self.lease=lease;self.activate=activate
    def read(self):
        def complete(vectors):
            names=[n for (n,p),v in vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
            if len(names)!=1:return False
            n=names[0]
            if not all((n,p) in vectors for p in ['CONNECTION','DEVICE_PORT']):return False
            if vectors[n,'CONNECTION']['values'].get('CONNECT')!='On':return True
            return all((n,p) in vectors for p in ['TELESCOPE_PARK','EQUATORIAL_EOD_COORD','TELESCOPE_TRACK_STATE','TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE','TELESCOPE_SLEW_RATE','OnStep Status'])
        vectors=inventory(device=self.name,wait_seconds=3,ready=complete)
        names=[n for (n,p),v in vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
        if len(names)!=1:raise CameraError('select-one-real-onstep-driver')
        self.name=names[0]
        if not complete(vectors):raise CameraError('mount-read-incomplete')
        def group(p):return vectors.get((self.name,p),dict(values={},state=None))
        self.rates=list(group('TELESCOPE_SLEW_RATE')['values'])
        return dict(name=self.name,connected=group('CONNECTION')['values'].get('CONNECT')=='On',
            port=group('DEVICE_PORT')['values'].get('PORT'),tracking=group('TELESCOPE_TRACK_STATE')['values'].get('TRACK_ON')=='On',
            moving=group('EQUATORIAL_EOD_COORD')['state']=='Busy' or any(
                v=='On' for p in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE'] for v in group(p)['values'].values()),
            parked={'On':True,'Off':False}.get(group('TELESCOPE_PARK')['values'].get('PARK')),rates=self.rates,
            rateLabels=[group('TELESCOPE_SLEW_RATE').get('labels',{}).get(r,r) for r in self.rates],
            coordinateState=group('EQUATORIAL_EOD_COORD')['state'],
            controllerError=group('OnStep Status')['values'].get('Error'),
            directionSupported=all((self.name,p) in vectors for p in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE']),
            trackingSupported=(self.name,'TELESCOPE_TRACK_STATE') in vectors)
    def send(self,group,values,kind='Switch'):
        if not self.name:raise CameraError('mount-not-selected')
        enables=(group=='CONNECTION' and values.get('CONNECT')=='On' or
                 group in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE'] and 'On' in values.values() or
                 group=='TELESCOPE_TRACK_STATE' and values.get('TRACK_ON')=='On')
        if enables and shutting_down():raise CameraError('system-shutting-down')
        xml='<new'+kind+'Vector device='+quoteattr(self.name)+' name='+quoteattr(group)+'>'
        xml+=''.join('<one'+kind+' name='+quoteattr(k)+'>'+str(v)+'</one'+kind+'>' for k,v in values.items())
        xml+='</new'+kind+'Vector>'
        with socket.create_connection(('127.0.0.1',7624),timeout=1) as sock:sock.sendall(xml.encode())
    def stop(self):
        if not self.name:self.read()
        for group,values in [
            ('TELESCOPE_ABORT_MOTION',dict(ABORT='On')),
            ('TELESCOPE_MOTION_NS',dict(MOTION_NORTH='Off',MOTION_SOUTH='Off')),
            ('TELESCOPE_MOTION_WE',dict(MOTION_WEST='Off',MOTION_EAST='Off')),
            ('TELESCOPE_TRACK_STATE',dict(TRACK_ON='Off',TRACK_OFF='On'))]:self.send(group,values)
    def connect(self):
        state=self.read()
        if state['connected'] and state['port']!='/dev/rfcomm0':raise CameraError('mount-connected-via-other-port')
        if not state['connected']:
            if state['port']!='/dev/rfcomm0':
                self.send('DEVICE_PORT',dict(PORT='/dev/rfcomm0'),'Text')
                if self.read()['port']!='/dev/rfcomm0':raise CameraError('mount-port-unconfirmed')
            self.send('CONNECTION',dict(CONNECT='On',DISCONNECT='Off'))
        deadline=time.monotonic()+18
        while time.monotonic()<deadline:
            try:state=self.read()
            except CameraError:
                time.sleep(.2);continue
            if state['connected']:
                self.stop()  # Driver/firmware may enable tracking on connection.
                state=self.read()
                if not state['tracking'] and not state['moving']:return state
            time.sleep(.2)
        raise CameraError('mount-connect-or-stop-unconfirmed')
    def disconnect(self):
        self.stop();state=self.wait_stopped()
        self.send('CONNECTION',dict(CONNECT='Off',DISCONNECT='On'))
        if self.read()['connected']:raise CameraError('mount-disconnect-unconfirmed')
    def wait_stopped(self):
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            try:
                state=self.read()
                if state['connected'] and not state['tracking'] and not state['moving']:return state
            except CameraError:pass
            time.sleep(.1)
        raise CameraError('mount-stop-unconfirmed')
    def initiate(self,group,values,duration,cancel):
        if not self.lease or not self.activate:raise CameraError('motor-watchdog-unavailable')
        with socket.create_connection(('127.0.0.1',7624),timeout=1) as observer:
            observer.settimeout(.1)
            observer.sendall(('<getProperties version="1.7" device='+quoteattr(self.name)+' name='+quoteattr(group)+'/>\n').encode())
            reservation=self.lease(duration)
            if cancel and cancel.is_set():raise CameraError('cancelled')
            self.send(group,values)
            parser=ET.XMLPullParser(events=['end']);parser.feed('<root>');deadline=time.monotonic()+3;total=0
            while time.monotonic()<deadline:
                if cancel and cancel.is_set():raise CameraError('cancelled')
                try:chunk=observer.recv(65536)
                except socket.timeout:continue
                if not chunk:break
                total+=len(chunk)
                if total>2000000:break
                parser.feed(chunk)
                for _,vector in parser.read_events():
                    if vector.tag.endswith('Vector'):
                        if vector.tag=='setSwitchVector' and vector.get('device')==self.name and vector.get('name')==group:
                            actual={x.get('name'):(x.text or '').strip() for x in vector}
                            if vector.get('state')!='Alert' and all(actual.get(k)==v for k,v in values.items()):
                                self.activate(reservation);return
                        vector.clear()
        raise CameraError('mount-start-unconfirmed')
    def move(self,direction,rate,duration=.4,cancel=None):
        state=self.read()
        if not state['connected'] or state['port']!='/dev/rfcomm0' or state['parked'] is not False or state['moving'] or state['coordinateState'] not in ['Idle','Ok']:raise CameraError('mount-not-idle-or-parked')
        if not state['directionSupported']:raise CameraError('manual-motion-unsupported')
        if state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        if type(duration) not in [int,float] or duration not in [.4,1,2,30]:raise CameraError('invalid-bench-duration',400)
        if type(rate) is not int or not 0<=rate<len(self.rates):raise CameraError('invalid-bench-rate',400)
        self.send('TELESCOPE_SLEW_RATE',{r:'On' if i==rate else 'Off' for i,r in enumerate(self.rates)})
        group,element={'north':('TELESCOPE_MOTION_NS','MOTION_NORTH'),'south':('TELESCOPE_MOTION_NS','MOTION_SOUTH'),
                       'east':('TELESCOPE_MOTION_WE','MOTION_EAST'),'west':('TELESCOPE_MOTION_WE','MOTION_WEST')}[direction]
        choices=['MOTION_NORTH','MOTION_SOUTH'] if group.endswith('NS') else ['MOTION_WEST','MOTION_EAST']
        self.initiate(group,{x:'On' if x==element else 'Off' for x in choices},duration,cancel)
    def track(self,cancel=None):
        state=self.read()
        if not state['connected'] or state['port']!='/dev/rfcomm0' or state['parked'] is not False or state['moving'] or not state['trackingSupported'] or state['coordinateState'] not in ['Idle','Ok']:raise CameraError('mount-not-idle-or-parked')
        if state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        self.initiate('TELESCOPE_TRACK_STATE',dict(TRACK_ON='On',TRACK_OFF='Off'),10,cancel)

class MountLink:
    def __init__(self,gate,camera,mount,session,native=None,helper=bluetooth):
        self.gate=gate;self.camera=camera;self.mount=mount;self.session=session
        self.native=native or NativeMount();self.helper=helper;self.lock=threading.RLock()
        self.state='idle';self.error=None;self.tests_enabled=False;self.cancel=threading.Event();self.requests={};self.attach_error=None
        def lease(seconds):
            value=self.helper('lease',dict(device=self.native.name,seconds=seconds,reserve=True))
            if not value.get('ok') or not value.get('independentWatchdog'):raise CameraError('motor-watchdog-unavailable')
            return value
        self.native.lease=lease
        def activate(reservation):
            if not self.helper('lease-activate',dict(token=reservation['token'])).get('ok'):raise CameraError('motor-watchdog-unavailable')
        self.native.activate=activate
    def snapshot(self):
        try:bt=self.helper('status');error=None
        except CameraError as e:bt=dict(available=False,devices=[]);error=e.code
        try:native=self.native.read()
        except Exception:native=None
        if native is None or not native['connected']:self.tests_enabled=False
        return dict(schemaVersion=1,source='onstep-link',bluetooth=bt,native=native,state=self.state,
                    error=self.error or error,benchArmed=self.tests_enabled,
                    ekosError=self.attach_error)
    def idle(self,check_devices=True):
        self.gate.check('mount-link')
        if self.mount.arm or self.mount.issued_owner or self.camera.arm:raise CameraError('disable-equipment-first')
        if self.camera.run and not self.camera.run.get('finished') or self.camera.live:raise CameraError('capture-active')
        if not check_devices:return
        vectors=inventory()
        if any(p=='CCD_EXPOSURE' and v['state']=='Busy' for (_,p),v in vectors.items()):raise CameraError('capture-active')
    def command(self,action,body):
        if action not in ['scan','pair','connect','disconnect','arm','release','jog','tracking','stop']:raise CameraError('action-denied',404)
        if not isinstance(body,dict) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',str(body.get('requestId',''))):raise CameraError('invalid-request',400)
        allowed={'requestId','address','pin'} if action in ['pair','connect','disconnect'] else {'requestId','benchConfirm'} if action=='arm' else {'requestId','direction','rate','duration'} if action=='jog' else {'requestId','keepEnabled'} if action=='stop' else {'requestId'}
        if set(body)-allowed:raise CameraError('invalid-request',400)
        if action=='jog' and body.get('direction') not in ['north','south','east','west']:raise CameraError('invalid-direction',400)
        if action=='jog' and (type(body.get('duration',.4)) not in [int,float] or body.get('duration',.4) not in [.4,1,2,30]):raise CameraError('invalid-bench-duration',400)
        if action=='stop' and type(body.get('keepEnabled',False)) is not bool:raise CameraError('invalid-request',400)
        digest=hashlib.sha256(json.dumps([action,body],sort_keys=True).encode()).hexdigest()
        with self.lock:
            key=body['requestId']
            if key in self.requests:
                old=self.requests[key]
                if old[0]!=digest:raise CameraError('request-id-reused')
                return old[1]
            if action in ['stop','release']:
                self.cancel.set()
                if action=='release' or not body.get('keepEnabled',False):self.tests_enabled=False
                try:self.helper('lease-stop')
                except CameraError:pass  # Still try the INDI stop if the broker is unavailable.
                self.native.stop();s=self.native.wait_stopped()
                if not s['connected'] or s['moving'] or s['tracking']:raise CameraError('mount-stop-unconfirmed')
                self.error=None
                response=dict(ok=True,accepted=True)
            else:
                if shutting_down():raise CameraError('system-shutting-down')
                if self.state!='idle':raise CameraError('mount-link-busy')
                self.idle(check_devices=action=='arm')
                if action=='arm':
                    if body.get('benchConfirm')!='MOTORES EM BANCADA':raise CameraError('bench-confirmation-required',400)
                    state=self.native.read()
                    if not state['connected']:raise CameraError('connect-mount-first')
                    self.native.stop();state=self.native.wait_stopped()
                    if state['tracking'] or state['moving']:raise CameraError('mount-stop-unconfirmed')
                    self.helper('lease-stop')
                    self.tests_enabled=True;self.error=None;response=dict(ok=True)
                else:
                    if action in ['jog','tracking'] and not self.tests_enabled:raise CameraError('bench-not-armed')
                    self.state=action;self.error=None;self.cancel=threading.Event()
                    payload=dict(body);payload.pop('requestId',None)
                    threading.Thread(target=self.worker,args=(action,payload,self.cancel),daemon=True).start()
                    response=dict(ok=True,accepted=True)
            self.requests[key]=(digest,response)
            if len(self.requests)>128:del self.requests[next(iter(self.requests))]
            return response
    def worker(self,action,body,cancel):
        try:
            with self.gate.hold('mount-link-'+action):
                self.idle()
                if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                if action=='scan':self.helper('scan')
                elif action=='pair':self.helper('pair',body)
                elif action=='connect':
                    self.helper('bind',body)
                    if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                    try:self.native.connect()
                    except Exception:
                        try:self.native.stop()
                        except Exception:pass
                        raise
                elif action=='disconnect':
                    self.tests_enabled=False;self.native.disconnect();self.helper('disconnect',body)
                else:
                    try:
                        if action=='jog':self.native.move(body['direction'],body.get('rate',0),body.get('duration',.4),cancel)
                        else:self.native.track(cancel)
                        cancel.wait(body.get('duration',.4) if action=='jog' else 10)
                    finally:self.native.stop()
                    s=self.native.wait_stopped()
                    if s['moving'] or s['tracking']:raise CameraError('mount-stop-unconfirmed')
            if action=='connect':
                try:
                    record=next(p for p in self.session.profile_reader() if p['eligible'] and p.get('attachOnly'))
                    self.session.command('start',dict(requestId=secrets.token_hex(16),profile=record['name']));self.attach_error=None
                except Exception as e:self.attach_error=getattr(e,'code','ekos-attach-unavailable')
        except Exception as e:
            self.error=getattr(e,'code',str(e) if isinstance(e,ValueError) else 'mount-link-unavailable')
            if action in ['jog','tracking']:self.tests_enabled=False
        finally:
            body.clear();self.state='idle'
