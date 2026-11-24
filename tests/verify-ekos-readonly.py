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
