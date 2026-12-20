"""No hardware: subprocesses are mocked; absence must never start KStars."""
from pathlib import Path
import importlib.util, subprocess
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ekos', root/'integration/ekos_readonly.py')
e = importlib.util.module_from_spec(spec); spec.loader.exec_module(e)


class Fake:
    def __init__(self, values): self.values=values; self.calls=[]; self.owner=None
    def bind(self, owner): self.owner=owner
    def query(self, key): self.calls.append(key); return self.values.get(key)


for owner in ['false', None]:
    reader=Fake({'owner':owner}); data=e.collect(reader, lambda:100)
    assert reader.calls==['owner'] and data['devices']['known'] is False
    assert data['readOnly'] and not data['commandsEnabled']
reader=Fake({'owner':'true','identity':None});data=e.collect(reader,lambda:100)
assert reader.calls==['owner','identity'] and data['kstars']['available'] is None
reader=Fake({'owner':'true','identity':':1.9','ekos':'0','indi':'2',
             'devices':'CCD Simulator\nTelescope Simulator','Capture':'0','Mount':'1'})
data=e.collect(reader,lambda:100)
assert data['devices']['names']==['CCD Simulator','Telescope Simulator']
assert data['modules']['Focus'] is None and data['ekos']=={'status':0,'indiStatus':2}
assert reader.owner==':1.9'
reader=Fake({'owner':'true','identity':':1.9','devices':'x'*97})
assert not e.collect(reader,lambda:100)['devices']['known']
reader=e.Reader();reader.executable='qdbus6'
with patch.object(e.subprocess,'run') as run:
    assert reader.query('ekos') is None;run.assert_not_called()
    reader.bind(':1.9');run.return_value=subprocess.CompletedProcess([],0,'0\n','')
    assert reader.query('ekos')=='0'
    args=run.call_args.args[0]
    assert args[2]==':1.9' and args[4]=='org.freedesktop.DBus.Properties.Get'
    assert run.call_args.kwargs.get('shell',False) is False
    try: reader.query('start')
    except KeyError: pass
    else: raise AssertionError('Arbitrary command accepted')
    run.side_effect=subprocess.TimeoutExpired('qdbus6',2)
    assert reader.query('ekos') is None
assert e.number('nan') is None and e.number('-1') is None
print('PASS: absent/disappearing KStars, unique owner, unavailable modules, timeout, command rejection and data allowlist')

class DeviceFake(Fake):
    def __init__(self, connected='On'):
        super().__init__({'owner':'true','identity':':1.9','devices':'Mount.1',
                         'profiles':'My rig\nMy rig','version':'3.8.2','scheduler':'0','schedulerProfile':'My rig'})
        self.connected=connected;self.reads=[]
    def device_properties(self,name):
        return {'CONNECTION.CONNECT','EQUATORIAL_EOD_COORD.RA','EQUATORIAL_EOD_COORD.DEC',
                'ABS_ROTATOR_ANGLE.ANGLE','CCD_INFO.CCD_MAX_X','SECRET.PASSWORD'}
    def device_value(self,name,field):
        self.reads.append(field)
        return {'connected':self.connected,'raHoursEOD':'23.9999','decDegreesEOD':'-25',
                'rotatorAngle':'nan','sensorWidthPx':'4752'}.get(field)

fake=DeviceFake();data=e.collect(fake,lambda:100)
assert data['configuration']['profileNames']==['My rig']
assert data['configuration']['version']=='3.8.2'
entry=data['equipment'][0]
assert entry['name']=='Mount.1' and entry['values']['raHoursEOD']==23.9999
assert entry['values']['rotatorAngle'] is None and entry['values']['sensorWidthPx']==4752
assert 'SECRET' not in str(data) and 'PASSWORD' not in str(data)
for connected in ['Off','Invalid']:
    fake=DeviceFake(connected);data=e.collect(fake,lambda:100)
    assert data['equipment'][0]['values']['raHoursEOD'] is None
    assert 'raHoursEOD' not in fake.reads and 'rotatorAngle' not in fake.reads
reader=e.Reader();reader.executable='qdbus6';reader.bind(':1.9')
with patch.object(e.subprocess,'run') as run:
    run.return_value=subprocess.CompletedProcess([],0,'Mount.1.CCD_INFO.CCD_MAX_X\nOther.CONNECTION.CONNECT','')
    assert reader.device_properties('Mount.1')=={'CCD_INFO.CCD_MAX_X'}
    reader.device_value('Mount.1','raHoursEOD')
    assert run.call_args.args[0][2]==':1.9'
    assert run.call_args.args[0][-3:]==['Mount.1','EQUATORIAL_EOD_COORD','RA']
    try:reader.device_value('Mount.1','password')
    except KeyError:pass
    else:raise AssertionError('Unlisted device field accepted')
    run.reset_mock();reader.deadline=0
    assert reader.query('version') is None;run.assert_not_called()
print('PASS: bounded inventory, profile names, disconnected positions hidden, NaN rejected and sensitive properties excluded')

class CaptureFake(DeviceFake):
    def __init__(self,connected='On',change=False):
        super().__init__(connected);self.values.update({'ekos':'2','indi':'2','Capture':'0',
              'captureSequence':'Running','captureCount':'2','captureActive':'0'})
        self.job_reads=[];self.active_reads=0;self.change=change
    def query(self,key):
        if key=='captureActive':
            self.active_reads+=1
            if self.change and self.active_reads>1:return '1'
        return super().query(key)
    def capture_job(self,field,job):
        self.job_reads.append((field,job));assert job==0
        return {'total':'10','completed':'3','duration':'30','remaining':'12'}[field]
fake=CaptureFake();c=e.collect(fake,lambda:100)['capture']
assert c['available'] and c['consistent'] and c['activeJob']['total']==10
assert c['activeJob']['completed']==3 and c['activeJob']['remainingSeconds']==12
assert c['activeJob']['exposurePercent']==60
fake=CaptureFake('Off');c=e.collect(fake,lambda:100)['capture'];assert not c['available'] and not fake.job_reads
fake=CaptureFake(change=True);c=e.collect(fake,lambda:100)['capture'];assert c['consistent'] is False and c['activeJob'] is None
fake=CaptureFake();fake.values['captureActive']='-1';fake.values['captureCount']='0'
c=e.collect(fake,lambda:100)['capture'];assert c['consistent'] and c['activeJob'] is None and not fake.job_reads
fake=CaptureFake();fake.values['captureActive']='99';c=e.collect(fake,lambda:100)['capture'];assert not c['consistent'] and not fake.job_reads
reader=e.Reader();reader.executable='qdbus6';reader.bind(':1.9')
with patch.object(e.subprocess,'run') as run:
    for bad in [-1,10000,True,'0']:
        assert reader.capture_job('total',bad) is None
    run.assert_not_called()
    try:reader.capture_job('start',0)
    except KeyError:pass
    else:raise AssertionError('Capture write method accepted')
print('PASS: capture queue only when ready/connected, counts/time/progress, changing queue rejected, invalid IDs never queried')

import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
reader=e.Reader();reader.bind(':1.9')
with patch('camera_control.Bus.active_capture_trains',return_value=[]),patch.object(reader,'_run') as run:
 assert reader.query('Capture') is None
 assert reader.query('captureCount') is None
 run.assert_not_called()
reader.capture_initialized=None
with patch('camera_control.Bus.active_capture_trains',return_value=[('active','Camera')]),patch.object(reader,'_run',side_effect=['0','0']) as run:
 assert reader.query('Capture')=='0'
 assert run.call_args_list[0].args[0][-2:]==['active','false']
print('PASS: Capture getters blocked until a live primary camera widget is verified')
