"""Explicit ONSTEPX transport and bounded bench motion through the existing INDI driver."""
import hashlib,json,re,secrets,socket,threading,time,math,xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
from camera_control import CameraError
from power.indi import inventory
from power.client import shutting_down
from indi_mount_channel import MountChannel
from mount_diagnostics import diagnostics,meridian_error,mount_geometry_error

SOCKET='/run/astro-mount-link/control.sock'

def rotator_tolerance(step):
    if type(step) not in [int,float] or not math.isfinite(step) or step<=0:return .1
    # Half a reported step plus the firmware's one-arcminute display precision.
    return max(.1,min(.5,step/2+1/60))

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
    def __init__(self,lease=None,activate=None,channel=None):self.name=None;self.rates=[];self.lease=lease;self.activate=activate;self.channel=channel;self.rotator_supported=False;self.timings={};self.timing_origin=None
    def mark(self,name):
        if self.timing_origin is not None:self.timings[name]=round((time.monotonic()-self.timing_origin)*1000,2)
    def read(self,fresh=False):
        def complete(vectors):
            names=[n for (n,p),v in vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
            if len(names)!=1:return False
            n=names[0]
            if not all((n,p) in vectors for p in ['CONNECTION','DEVICE_PORT']):return False
            if vectors[n,'CONNECTION']['values'].get('CONNECT')!='On':return True
            return all((n,p) in vectors for p in ['TELESCOPE_PARK','EQUATORIAL_EOD_COORD','TELESCOPE_TRACK_STATE','TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE','TELESCOPE_SLEW_RATE','OnStep Status'])
        vectors=self.channel.inventory(device=self.name,wait_seconds=3,ready=complete,fresh=fresh) if self.channel else inventory(device=self.name,wait_seconds=3,ready=complete)
        names=[n for (n,p),v in vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
        if len(names)!=1:raise CameraError('select-one-real-onstep-driver')
        self.name=names[0]
        if not complete(vectors):raise CameraError('mount-read-incomplete')
        def group(p):return vectors.get((self.name,p),dict(values={},state=None))
        self.rates=list(group('TELESCOPE_SLEW_RATE')['values'])
        rv=group('ABS_ROTATOR_ANGLE');limits=rv.get('limits',{}).get('ANGLE',{})
        try:
            angle=float(rv['values']['ANGLE']);minimum=float(limits['min']);maximum=float(limits['max'])
            self.rotator_supported=all(math.isfinite(x) for x in [angle,minimum,maximum]) and minimum<maximum and 'ABORT' in group('ROTATOR_ABORT_MOTION')['values']
        except (KeyError,ValueError,TypeError):angle=minimum=maximum=None;self.rotator_supported=False
        result=dict(name=self.name,connected=group('CONNECTION')['values'].get('CONNECT')=='On',
            driverReady=group('ASTROBERRY_POLLING')['values'].get('STATE','ready')=='ready',
            port=group('DEVICE_PORT')['values'].get('PORT'),tracking=group('TELESCOPE_TRACK_STATE')['values'].get('TRACK_ON')=='On',
            moving=group('EQUATORIAL_EOD_COORD')['state']=='Busy' or any(
                v=='On' for p in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE'] for v in group(p)['values'].values()),
            parked={'On':True,'Off':False}.get(group('TELESCOPE_PARK')['values'].get('PARK')),rates=self.rates,
            selectedRate=next((i for i,r in enumerate(self.rates) if group('TELESCOPE_SLEW_RATE')['values'][r]=='On'),None),
            rateLabels=[group('TELESCOPE_SLEW_RATE').get('labels',{}).get(r,r) for r in self.rates],
            coordinateState=group('EQUATORIAL_EOD_COORD')['state'],
            controllerError=group('OnStep Status')['values'].get('Error'),
            directionSupported=all((self.name,p) in vectors for p in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE']),
            trackingSupported=(self.name,'TELESCOPE_TRACK_STATE') in vectors,
            rotator=dict(supported=self.rotator_supported,angle=angle,minimum=minimum,maximum=maximum,state=rv['state']))
        result['diagnostics']=diagnostics(result['connected'],result['driverReady'],result['controllerError'],result['rotator'],group('Minutes Past Meridian')['values'])
        result['rotator']['zeroSupported']='ANGLE' in group('SYNC_ROTATOR_ANGLE')['values']
        result['rotator']['command']=group('ASTROBERRY_ROTATOR_COMMAND')['values']
        try:
            step=float(group('ASTROBERRY_ROTATOR_STEP')['values'].get('DEGREES',0))
            result['rotator']['stepDegrees']=step if math.isfinite(step) and step>0 else None
        except (ValueError,TypeError):result['rotator']['stepDegrees']=None
        return result
    def send(self,group,values,kind='Switch',cancel=None):
        if not self.name:raise CameraError('mount-not-selected')
        enables=(group=='CONNECTION' and values.get('CONNECT')=='On' or
                 group in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE'] and 'On' in values.values() or
                 group=='TELESCOPE_TRACK_STATE' and values.get('TRACK_ON')=='On' or group in ['ABS_ROTATOR_ANGLE','SYNC_ROTATOR_ANGLE'])
        if enables and shutting_down():raise CameraError('system-shutting-down')
        xml='<new'+kind+'Vector device='+quoteattr(self.name)+' name='+quoteattr(group)+'>'
        xml+=''.join('<one'+kind+' name='+quoteattr(k)+'>'+str(v)+'</one'+kind+'>' for k,v in values.items())
        xml+='</new'+kind+'Vector>'
        if self.channel:self.channel.send(xml,cancel=cancel)
        else:
            with socket.create_connection(('127.0.0.1',7624),timeout=1) as sock:sock.sendall(xml.encode())
    def stop(self):
        if not self.name:self.read()
        if self.rotator_supported:self.send('ROTATOR_ABORT_MOTION',dict(ABORT='On'))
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
        stopped=False
        while time.monotonic()<deadline:
            try:state=self.read()
            except CameraError:
                time.sleep(.2);continue
            if state['connected']:
                if not stopped:
                    self.stop()  # Driver/firmware may enable tracking on connection.
                    stopped=True
                state=self.read(fresh=True)
                if state.get('driverReady',True) and not state['tracking'] and not state['moving']:return state
            else:stopped=False
            time.sleep(.2)
        raise CameraError('mount-connect-or-stop-unconfirmed')
    def disconnect(self):
        self.stop();state=self.wait_stopped()
        self.send('CONNECTION',dict(CONNECT='Off',DISCONNECT='On'))
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            try:
                if not self.read(fresh=True)['connected']:return
            except CameraError:pass
            time.sleep(.1)
        raise CameraError('mount-disconnect-unconfirmed')
    def wait_stopped(self):
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            try:
                state=self.read(fresh=True)
                if state['connected'] and not state['tracking'] and not state['moving'] and state.get('rotator',{}).get('state')!='Busy':return state
            except CameraError:pass
            time.sleep(.1)
        raise CameraError('mount-stop-unconfirmed')
    def initiate(self,group,values,duration,cancel):
        if not self.lease or not self.activate:raise CameraError('motor-watchdog-unavailable')
        if self.channel:
            reservation=self.lease(duration)
            self.mark('watchdogReadyMs')
            with self.channel.condition:before=self.channel.sequence
            self.send(group,values,cancel=cancel)
            self.mark('sentToIndiMs')
            deadline=time.monotonic()+3
            with self.channel.condition:
                while time.monotonic()<deadline:
                    if cancel and cancel.is_set():raise CameraError('cancelled')
                    vector=self.channel.vectors.get((self.name,group),{})
                    if self.channel.revisions.get((self.name,group),0)>before and vector.get('state')!='Alert' and all(vector.get('values',{}).get(k)==v for k,v in values.items()):
                        self.mark('indiAcknowledgedMs');self.activate(reservation);return
                    self.channel.condition.wait(.05)
            raise CameraError('mount-start-unconfirmed')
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
    def move(self,direction,rate,duration=.4,cancel=None,recovery=False):
        self.timing_origin=time.monotonic();self.timings={}
        state=self.read(fresh=True)
        self.mark('safetyReadMs')
        if not state.get('driverReady',True):raise CameraError('mount-initializing')
        allowed_coordinates=['Idle','Ok','Alert'] if recovery and meridian_error(state['controllerError']) else ['Idle','Ok']
        if not state['connected'] or state['port']!='/dev/rfcomm0' or state['parked'] is not False or state['moving'] or state['coordinateState'] not in allowed_coordinates:raise CameraError('mount-not-idle-or-parked')
        if not state['directionSupported']:raise CameraError('manual-motion-unsupported')
        if meridian_error(state['controllerError']):
            if not recovery:raise CameraError('meridian-recovery-required')
            if state['tracking']:raise CameraError('mount-not-idle-or-parked')
            # Normal manual commands only; never disable firmware limits.
            if direction not in ['east','west'] or duration not in [.4,1,2] or type(rate) is not int or not 3<=rate<=min(7,len(self.rates)-1):raise CameraError('invalid-meridian-recovery',400)
        elif state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        elif recovery:raise CameraError('meridian-recovery-not-needed')
        if type(duration) not in [int,float] or duration not in [.4,1,2,30]:raise CameraError('invalid-bench-duration',400)
        if type(rate) is not int or not 0<=rate<len(self.rates):raise CameraError('invalid-bench-rate',400)
        if state['selectedRate']!=rate:self.send('TELESCOPE_SLEW_RATE',{r:'On' if i==rate else 'Off' for i,r in enumerate(self.rates)})
        self.mark('speedReadyMs')
        group,element={'north':('TELESCOPE_MOTION_NS','MOTION_NORTH'),'south':('TELESCOPE_MOTION_NS','MOTION_SOUTH'),
                       'east':('TELESCOPE_MOTION_WE','MOTION_EAST'),'west':('TELESCOPE_MOTION_WE','MOTION_WEST')}[direction]
        choices=['MOTION_NORTH','MOTION_SOUTH'] if group.endswith('NS') else ['MOTION_WEST','MOTION_EAST']
        self.initiate(group,{x:'On' if x==element else 'Off' for x in choices},duration,cancel)
    def track(self,cancel=None):
        state=self.read()
        if not state.get('driverReady',True):raise CameraError('mount-initializing')
        if not state['connected'] or state['port']!='/dev/rfcomm0' or state['parked'] is not False or state['moving'] or not state['trackingSupported'] or state['coordinateState'] not in ['Idle','Ok']:raise CameraError('mount-not-idle-or-parked')
        if state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        self.initiate('TELESCOPE_TRACK_STATE',dict(TRACK_ON='On',TRACK_OFF='Off'),10,cancel)

    def rotate(self,angle,cancel):
        state=self.read(fresh=True);r=state['rotator']
        if not state.get('driverReady',True):raise CameraError('mount-initializing')
        if not self.channel or not r['supported'] or not state['connected'] or state['port']!='/dev/rfcomm0':raise CameraError('rotator-unavailable')
        if state['moving'] or state['tracking'] or r['state'] not in ['Idle','Ok','Alert']:raise CameraError('mount-not-idle-or-parked')
        # These geometric limits belong to RA/DEC, independent from AXIS3.
        if not mount_geometry_error(state['controllerError']) and state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        if type(angle) not in [int,float] or not math.isfinite(angle) or not max(-90,r['minimum'])<=angle<=min(90,r['maximum']):raise CameraError('invalid-rotator-angle',400)
        if abs(r['angle']-angle)<=.1:return
        reservation=self.lease(30,kind='rotator')
        with self.channel.condition:before=self.channel.sequence
        self.send('ABS_ROTATOR_ANGLE',dict(ANGLE=angle),'Number',cancel=cancel)
        deadline=time.monotonic()+3;activated=False
        with self.channel.condition:
            while True:
                if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                vector=self.channel.vectors.get((self.name,'ABS_ROTATOR_ANGLE'),{})
                fresh=self.channel.revisions.get((self.name,'ABS_ROTATOR_ANGLE'),0)>before
                if fresh:
                    if vector.get('state')=='Alert':raise CameraError('rotator-driver-error')
                    if not activated:
                        self.activate(reservation);activated=True;deadline=time.monotonic()+30
                    try:actual=float(vector['values']['ANGLE'])
                    except (KeyError,TypeError,ValueError):actual=None
                    if vector.get('state') in ['Idle','Ok'] and actual is not None and math.isfinite(actual) and abs(actual-angle)<=rotator_tolerance(r.get('stepDegrees')):return
                if time.monotonic()>=deadline:raise CameraError('rotator-timeout')
                self.channel.condition.wait(.05)

    def zero_rotator(self,cancel):
        state=self.read(fresh=True);r=state['rotator']
        if state['port']!='/dev/rfcomm0' or not state['connected'] or not state['driverReady'] or not r.get('zeroSupported') or not self.channel:raise CameraError('rotator-zero-unavailable')
        if state['moving'] or state['tracking'] or r['state'] not in ['Idle','Ok']:raise CameraError('mount-not-idle-or-parked')
        if not mount_geometry_error(state['controllerError']) and state['controllerError'] not in [None,'None','No Error','No error','']:raise CameraError('onstep-controller-error')
        with self.channel.condition:before=self.channel.sequence
        self.send('SYNC_ROTATOR_ANGLE',dict(ANGLE=0),'Number',cancel=cancel)
        deadline=time.monotonic()+6
        with self.channel.condition:
            while time.monotonic()<deadline:
                if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                v=self.channel.vectors.get((self.name,'SYNC_ROTATOR_ANGLE'),{})
                if self.channel.revisions.get((self.name,'SYNC_ROTATOR_ANGLE'),0)>before:
                    if v.get('state')=='Alert':raise CameraError('rotator-zero-failed')
                    angle=self.channel.vectors.get((self.name,'ABS_ROTATOR_ANGLE'),{}).get('values',{}).get('ANGLE')
                    if v.get('state')=='Ok' and angle is not None and abs(float(angle))<=.1:return
                self.channel.condition.wait(.05)
        raise CameraError('rotator-zero-unconfirmed')

class MountLink:
    def __init__(self,gate,camera,mount,session,native=None,helper=bluetooth):
        self.gate=gate;self.camera=camera;self.mount=mount;self.session=session
        self.native=native or NativeMount(channel=MountChannel());self.helper=helper;self.lock=threading.RLock()
        self.state='idle';self.error=None;self.tests_enabled=False;self.rotator_enabled=False;self.cancel=threading.Event();self.requests={};self.attach_error=None
        self.worker_done=threading.Event();self.worker_done.set();self.operation_id=0;self.phase='idle';self.control_epoch=0
        def lease(seconds,kind='mount'):
            value=self.helper('lease',dict(device=self.native.name,seconds=seconds,reserve=True,kind=kind))
            if not value.get('ok') or not value.get('independentWatchdog'):raise CameraError('motor-watchdog-unavailable')
            return value
        self.native.lease=lease
        def activate(reservation):
            if not self.helper('lease-activate',dict(token=reservation['token'])).get('ok'):raise CameraError('motor-watchdog-unavailable')
        self.native.activate=activate
    def snapshot(self):
        try:bt=self.helper('status');error=bt.get('motorWatchdog',{}).get('error')
        except CameraError as e:bt=dict(available=False,devices=[]);error=e.code
        try:native=self.native.read()
        except Exception:native=None
        if native is None or not native['connected'] or error:self.tests_enabled=False;self.rotator_enabled=False
        return dict(schemaVersion=1,source='onstep-link',bluetooth=bt,native=native,state=self.state,
                    error=self.error or error,benchArmed=bool(native and native['connected'] and native.get('driverReady',True)),
                    ekosError=self.attach_error,operationId=self.operation_id,phase=self.phase,controlEpoch=self.control_epoch,rotatorEnabled=bool(native and native['connected'] and native.get('driverReady',True) and native.get('rotator',{}).get('supported')),latencyMs=getattr(self.native,'timings',{}))
    def idle(self,check_devices=True):
        self.gate.check('mount-link')
        if self.mount.issued_owner:raise CameraError('equipment-operation-active')
        if self.camera.run and not self.camera.run.get('finished') or self.camera.live:raise CameraError('capture-active')
        if not check_devices:return
        channel=getattr(self.native,'channel',None)
        vectors=channel.inventory() if channel else inventory()
        if any(p=='CCD_EXPOSURE' and v['state']=='Busy' for (_,p),v in vectors.items()):raise CameraError('capture-active')
        if any(p=='ABS_ROTATOR_ANGLE' and v['state']=='Busy' for (_,p),v in vectors.items()):raise CameraError('equipment-operation-active')
    def command(self,action,body):
        if action not in ['scan','pair','forget','repair','connect','disconnect','arm','release','jog','tracking','stop','rotator-arm','rotator-rotate','rotator-zero']:raise CameraError('action-denied',404)
        if not isinstance(body,dict) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}',str(body.get('requestId',''))):raise CameraError('invalid-request',400)
        allowed={'requestId','address','pin'} if action in ['pair','connect','disconnect'] else {'requestId','benchConfirm','epoch'} if action=='arm' else {'requestId','rotatorConfirm','epoch'} if action=='rotator-arm' else {'requestId','zeroConfirm','epoch'} if action=='rotator-zero' else {'requestId','angle','epoch'} if action=='rotator-rotate' else {'requestId','direction','rate','duration','epoch','recoveryConfirm'} if action=='jog' else {'requestId','epoch'} if action=='tracking' else {'requestId','keepEnabled'} if action=='stop' else {'requestId'}
        if action in ('forget','repair'):
            allowed={'requestId','address','confirmed'}
            if action=='repair':allowed.add('pin')
            address=body.get('address')
            pin=body.get('pin','')
            if (body.get('confirmed') is not True or not isinstance(address,str)
                    or not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}',address)
                    or not isinstance(pin,str) or not re.fullmatch(r'[ -~]{0,16}',pin)):
                raise CameraError('invalid-request',400)
        if set(body)-allowed:raise CameraError('invalid-request',400)
        if action=='jog' and 'recoveryConfirm' in body and body['recoveryConfirm']!='RECUPERAR MERIDIANO':raise CameraError('invalid-request',400)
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
                self.control_epoch+=1
                self.cancel.set()
                self.phase='stopping'
                if action=='release' or not body.get('keepEnabled',False):self.tests_enabled=False;self.rotator_enabled=False
                try:self.helper('lease-stop')
                except CameraError:pass  # Still try the INDI stop if the broker is unavailable.
                self.native.stop();s=self.native.wait_stopped()
                if not s['connected'] or s['moving'] or s['tracking']:raise CameraError('mount-stop-unconfirmed')
                if not self.worker_done.wait(8):raise CameraError('mount-worker-stop-unconfirmed')
                self.state='idle';self.phase='idle'
                self.error=None
                response=dict(ok=True,accepted=True,controlEpoch=self.control_epoch,state='idle')
            else:
                if shutting_down():raise CameraError('system-shutting-down')
                if self.state!='idle':raise CameraError('mount-link-busy')
                self.idle(check_devices=action in ['arm','rotator-arm'])
                if action in ['arm','rotator-arm']:
                    if action=='arm' and body.get('benchConfirm')!='MOTORES EM BANCADA':raise CameraError('bench-confirmation-required',400)
                    if action=='rotator-arm' and body.get('rotatorConfirm')!='ROTACIONADOR LIVRE':raise CameraError('rotator-confirmation-required',400)
                    if type(body.get('epoch')) is not int or body['epoch']!=self.control_epoch:raise CameraError('motor-intent-expired')
                    state=self.native.read()
                    if not state['connected']:raise CameraError('connect-mount-first')
                    if not state.get('driverReady',True):raise CameraError('mount-initializing')
                    if action=='rotator-arm' and not state.get('rotator',{}).get('supported'):raise CameraError('rotator-unavailable')
                    self.native.stop();state=self.native.wait_stopped()
                    if state['tracking'] or state['moving']:raise CameraError('mount-stop-unconfirmed')
                    self.helper('lease-stop')
                    self.control_epoch+=1;self.tests_enabled=action=='arm';self.rotator_enabled=action=='rotator-arm';self.error=None;response=dict(ok=True,controlEpoch=self.control_epoch)
                else:
                    if action in ['jog','tracking','rotator-rotate','rotator-zero']:
                        current=self.native.read()
                        if not current['connected']:raise CameraError('connect-mount-first')
                        if not current.get('driverReady',True):raise CameraError('mount-initializing')
                    if action in ['jog','tracking','rotator-rotate','rotator-zero'] and (type(body.get('epoch')) is not int or body['epoch']!=self.control_epoch):raise CameraError('motor-intent-expired')
                    if action=='rotator-zero' and body.get('zeroConfirm')!='DEFINIR ZERO':raise CameraError('rotator-zero-confirmation-required',400)
                    self.state=action;self.error=None;self.cancel=threading.Event()
                    self.operation_id+=1;self.phase='starting';self.worker_done.clear()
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
                elif action in ('forget','repair'):
                    address=body['address']
                    if self.native.read()['connected']:raise CameraError('disconnect-onstep-first')
                    self.phase='forgetting'
                    self.helper('forget',dict(address=address))
                    if action=='repair':
                        self.phase='scanning'
                        devices=self.helper('scan')['devices']
                        if not any(d['address']==address and d['name']=='ONSTEPX' for d in devices):
                            raise CameraError('onstep-not-rediscovered')
                        if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                        if self.native.read()['connected']:raise CameraError('disconnect-onstep-first')
                        self.phase='pairing'
                        result=self.helper('pair',dict(address=address,pin=body.get('pin','')))
                        if not any(d['address']==address and d['paired'] and d['trusted'] for d in result['devices']):
                            raise CameraError('pairing-failed')
                elif action=='connect':
                    self.helper('bind',body)
                    if cancel.is_set() or shutting_down():raise CameraError('cancelled')
                    try:self.native.connect()
                    except Exception:
                        try:self.native.stop()
                        except Exception:pass
                        raise
                elif action=='disconnect':
                    self.tests_enabled=False;self.rotator_enabled=False;self.native.disconnect();self.helper('disconnect',body)
                else:
                    try:
                        if action=='jog':self.native.move(body['direction'],body.get('rate',0),body.get('duration',.4),cancel,**({'recovery':True} if body.get('recoveryConfirm')=='RECUPERAR MERIDIANO' else {}))
                        elif action=='rotator-rotate':self.native.rotate(body.get('angle'),cancel)
                        elif action=='rotator-zero':self.native.zero_rotator(cancel);self.rotator_enabled=False
                        else:self.native.track(cancel)
                        self.phase='running'
                        if action not in ['rotator-rotate','rotator-zero']:cancel.wait(body.get('duration',.4) if action=='jog' else 10)
                    finally:
                        self.phase='stopping';self.native.stop()
                        s=self.native.wait_stopped()
                        if s['moving'] or s['tracking']:raise CameraError('mount-stop-unconfirmed')
                        if not self.helper('lease-stop').get('ok'):raise CameraError('motor-stop-unconfirmed')
            if action=='connect':
                try:
                    record=next(p for p in self.session.profile_reader() if p['eligible'] and p.get('attachOnly'))
                    self.session.command('start',dict(requestId=secrets.token_hex(16),profile=record['name']));self.attach_error=None
                except Exception as e:self.attach_error=getattr(e,'code','ekos-attach-unavailable')
        except Exception as e:
            self.error=getattr(e,'code',str(e) if isinstance(e,ValueError) else 'mount-link-unavailable')
            if action in ['jog','tracking','rotator-rotate','rotator-zero'] and self.error!='cancelled':self.tests_enabled=False;self.rotator_enabled=False
        finally:
            body.clear();self.state='idle';self.phase='idle';self.worker_done.set()
