import threading
import time
from .config import battery
from .protocol import decode,GPS_COMMANDS,MOUNT_COMMANDS


class PowerCore:
    def __init__(self,c,factory,indicators=lambda:(0,0),prepare=lambda:None,poweroff=lambda:None,
                 clock=time.monotonic,wall=time.time,event=lambda text:None,inhibit=lambda:None,record=lambda value:None):
        self.c=c;self.factory=factory;self.indicators=indicators;self.prepare=prepare;self.poweroff=poweroff
        self.clock=clock;self.wall=wall;self.event=event;self.lock=threading.RLock();self.bus=None
        self.inhibit=inhibit
        self.connected=False;self.telemetry=None;self.valid_at=None;self.valid_mono=None
        self.sent=None;self.desired=(0,0);self.next_try=0;self.phase='idle';self.reason=None;self.error=None
        self.requests={};self.trace=[];self.shutdown_thread=None;self.override_until=0
        self.battery_state=None
        self.record=record;self.failure_stage=None;self.failure_code=None;self.attempts=0;self.retry_at=0;self.previous_shutdown=None

    def snapshot(self):
        with self.lock:
            fresh=bool(self.connected and self.valid_mono is not None and 0<=self.clock()-self.valid_mono<=self.c['stale_seconds'])
            b=battery(self.telemetry['battery_mv'],self.c) if fresh else None
            return dict(schemaVersion=1,source='astro-power',available=True,connected=fresh,
                        simulated=self.c['mode']=='simulation',battery=b,lastValidAt=self.valid_at,
                        boardEnabled=self.c.get('board_enabled',True),
                        shutdownThresholdMv=self.c.get('host_shutdown_mv'),
                        phase=self.phase,reason=self.reason,error=self.error,realShutdownEnabled=self.c['real_shutdown'],
                        failureStage=self.failure_stage,failureCode=self.failure_code,shutdownAttempts=self.attempts,
                        retryInSeconds=max(0,round(self.retry_at-self.clock(),1)) if self.phase=='failed' else None,
                        previousShutdown=self.previous_shutdown,
                        board=dict(self.telemetry) if fresh else None,
                        indicators=dict(gpsFix=self.desired[0],mount=self.desired[1]),
                        trace=list(self.trace) if self.c['mode']=='simulation' else [])

    def tick(self):
        with self.lock:
            if not self.c.get('board_enabled',True):
                self.connected=False;self.error='board-disabled';self.desired=self.indicators();return
            if self.clock()<self.next_try:return
            try:
                if self.bus is None:self.bus=self.factory()
                data=decode(self.bus.read());reconnected=not self.connected
                self.connected=True;self.telemetry=data;self.valid_at=self.wall();self.valid_mono=self.clock()
                self.error=(self.failure_code or self.error) if self.phase=='failed' else None
                threshold=self.c.get('host_shutdown_mv')
                ready=self.phase=='idle' or self.phase=='failed' and self.clock()>=self.retry_at
                if self.c['mode']=='real' and threshold is not None and data['battery_mv']<=threshold and ready:
                    self.request_shutdown('battery')
                if reconnected:self.event('board communication restored');self.sent=None
                level=battery(data['battery_mv'],self.c)['state']
                if level!=self.battery_state and level in ['low','critical']:self.event('battery '+level)
                self.battery_state=level
                if self.phase=='idle' and self.clock()>=self.override_until:self.desired=self.indicators()
                gps,mount=self.desired
                current=(GPS_COMMANDS.get(gps,0x10),MOUNT_COMMANDS.get(mount,0x20))
                for index,command in enumerate(current):
                    if self.sent is None or self.sent[index]!=command:self.bus.write(command)
                self.sent=current
                if data['power'] in [1,2] and (self.phase=='idle' or self.phase=='failed' and self.clock()>=self.retry_at):
                    self.request_shutdown('mcu',notify=False)
            except (OSError,ValueError,TimeoutError):
                if self.connected or self.error!='board-unavailable':self.event('board communication lost/unavailable; reconnect scheduled')
                self.connected=False;self.error='board-unavailable';self.sent=None
                if self.bus:
                    try:self.bus.close()
                    except OSError:pass
                self.bus=None;self.next_try=self.clock()+self.c['reconnect_seconds']

    def request_shutdown(self,reason,notify=True,linux=False):
        with self.lock:
            if reason not in ['pwa','mcu','linux','diagnostic','battery']:raise ValueError('invalid-shutdown-reason')
            if self.phase=='failed':
                if self.shutdown_thread and self.shutdown_thread.is_alive() or reason in ['battery','mcu'] and self.clock()<self.retry_at:
                    return dict(ok=False,accepted=False,simulated=self.c['mode']=='simulation',phase=self.phase)
            elif self.phase!='idle':return dict(ok=self.phase!='blocked',accepted=self.phase!='blocked',simulated=self.c['mode']=='simulation',phase=self.phase)
            simulated=self.c['mode']=='simulation'
            if not simulated and not self.c['real_shutdown']:
                self.phase='blocked';self.reason=reason;self.event('shutdown requested but real shutdown is disabled')
                return dict(ok=False,accepted=False,simulated=False,phase=self.phase)
            if not simulated:
                self.attempts+=1;self.reason=reason
                try:self.inhibit()
                except OSError as error:
                    self._failure('inhibit',error)
                    return dict(ok=False,accepted=False,simulated=False,phase=self.phase)
            self.phase='preparing';self.reason=reason;self.event('shutdown requested: '+reason)
            self.error=None;self._record()
            if notify and not linux and self.bus:
                try:self.bus.write(1)
                except OSError:self.event('MCU shutdown notification unavailable')
            if simulated:
                if linux:
                    self.trace=['quiesce-simulated','sync-simulated','NO-MCU-SHUTDOWN-OR-CUT']
                    self.phase='quiesced-simulated';return dict(ok=True,accepted=True,simulated=True,phase=self.phase)
                self.trace=['block-new-operations','quiesce-devices','sync-files','linux-poweroff-simulated','late-cut-simulated']
                if self.bus:
                    try:self.bus.write(2)  # MockBus only. Real transport never gets this here.
                    except OSError:pass
                self.phase='simulated';return dict(ok=True,accepted=True,simulated=True,phase=self.phase)
            self.shutdown_thread=threading.Thread(target=self._shutdown,args=(linux,),daemon=True)
            self.shutdown_thread.start()
            return dict(ok=True,accepted=True,simulated=False,phase=self.phase)

    def _record(self):
        try:self.record(dict(phase=self.phase,reason=self.reason,attempt=self.attempts,stage=self.failure_stage,error=self.failure_code))
        except Exception:self.event('shutdown diagnostic persistence unavailable')

    def _failure(self,stage,error):
        with self.lock:
            self.phase='failed';self.failure_stage=stage
            self.failure_code='shutdown-'+stage+'-'+type(error).__name__
            self.error=self.failure_code;self.retry_at=self.clock()+min(10,2**min(self.attempts,4))
            self._record()
        self.event('shutdown failed at '+stage+'; retry available; physical cut NOT authorized by service')

    def _shutdown(self,linux):
        stage='prepare'
        try:
            try:self.prepare()
            except Exception as error:
                # A best-effort preparation failure must not strand a low battery.
                self._failure('prepare',error)
                if linux:return
            stage='poweroff'
            with self.lock:self.phase='quiesced' if linux else 'poweroff-requested'
            if not linux:self.poweroff()
            self._record()
        except Exception as error:self._failure(stage,error)

    def command(self,data):
        action=data.get('action')
        if action=='status':return self.snapshot()
        if action=='shutdown':
            if data.get('confirm')!='DESLIGAR' or not isinstance(data.get('requestId'),str) or not 16<=len(data['requestId'])<=80:raise ValueError('shutdown-confirmation-required')
            with self.lock:
                key=data['requestId']
                if key in self.requests:return self.requests[key]
                result=self.request_shutdown('pwa');self.requests[key]=result
                if len(self.requests)>64:del self.requests[next(iter(self.requests))]
                return result
        if action=='system-prepare':
            # Also used during reboot: no command 01/02, no recursive poweroff.
            self.request_shutdown('linux',notify=False,linux=True)
            thread=self.shutdown_thread
            if thread:thread.join(18)
            return dict(ok=self.phase in ['quiesced','simulated','quiesced-simulated','blocked','poweroff-requested'],phase=self.phase)
        if action=='simulate':
            if self.c['mode']!='simulation':raise ValueError('simulation-only')
            with self.lock:
                if self.bus is None:self.bus=self.factory()
                if set(data)-{'action','connected','millivolts','gpsFix','mount','power','failures','reset'}:raise ValueError('invalid-simulation-fields')
                if 'connected' in data:
                    if type(data['connected']) is not bool:raise ValueError('invalid-simulation')
                    self.bus.connected=data['connected']
                for key,attr,values in [('gpsFix',None,[0,2,3]),('mount',None,[0,1,2]),('power','power',[0,1,2])]:
                    if key in data and (type(data[key]) is not int or data[key] not in values):raise ValueError('invalid-simulation')
                if 'millivolts' in data:
                    if type(data['millivolts']) is not int or not 6000<=data['millivolts']<=15000:raise ValueError('invalid-simulation')
                    self.bus.mv=data['millivolts']
                if 'failures' in data:
                    if type(data['failures']) is not int or not 0<=data['failures']<=100:raise ValueError('invalid-simulation')
                    self.bus.failures=data['failures']
                if 'power' in data:self.bus.power=data['power']
                self.desired=(data.get('gpsFix',self.desired[0]),data.get('mount',self.desired[1]));self.override_until=float('inf')
                if data.get('reset') is True:self.phase='idle';self.reason=None;self.bus.power=0;self.bus.low_since=None;self.trace=[]
                self.next_try=0
            self.tick();return self.snapshot()
        if action=='indicators':
            if data.get('confirm')!='TESTAR LEDS' or data.get('gpsFix') not in [0,2,3] or data.get('mount') not in [0,1,2]:raise ValueError('indicator-confirmation-required')
            with self.lock:self.desired=(data['gpsFix'],data['mount']);self.override_until=self.clock()+10;self.sent=None
            self.tick();return self.snapshot()
        raise ValueError('action-denied')
