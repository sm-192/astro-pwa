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
