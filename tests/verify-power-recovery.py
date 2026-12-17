"""Shutdown failure fixtures only: NO real I2C, systemctl or poweroff."""
import sys,tempfile,json,subprocess
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from power.core import PowerCore
from power.config import DEFAULTS
from power.protocol import MockBus
from power.service import request_poweroff
from power.diagnostics import record_shutdown,previous_shutdown

c=dict(DEFAULTS,mode='real',real_shutdown=True,host_shutdown_mv=9600)
now=[0.];bus=MockBus(c,clock=lambda:now[0]);bus.connected=True;bus.mv=9500
calls=[];reports=[]
def flaky():
 calls.append('poweroff')
 if len(calls)==1:raise subprocess.CalledProcessError(1,['fixture'])
core=PowerCore(c,lambda:bus,poweroff=flaky,clock=lambda:now[0],record=reports.append)
core.tick();core.shutdown_thread.join(2)
assert core.phase=='failed' and core.failure_stage=='poweroff' and len(calls)==1
assert core.snapshot()['error']=='shutdown-poweroff-CalledProcessError'
core.tick();assert len(calls)==1 and core.snapshot()['error'] is not None
now[0]=2;core.tick();core.shutdown_thread.join(2)
assert core.phase=='poweroff-requested' and len(calls)==2 and core.attempts==2 and 2 not in bus.writes
assert any(r['phase']=='failed' for r in reports)

# A new explicit confirmation retries failed shutdown, rather than returning
# a success envelope that never executes anything. Duplicate IDs remain safe.
calls.clear();core=PowerCore(c,lambda:bus,poweroff=flaky)
core.command(dict(action='shutdown',confirm='DESLIGAR',requestId='fixture-first-000001'));core.shutdown_thread.join(2)
assert core.phase=='failed'
body=dict(action='shutdown',confirm='DESLIGAR',requestId='fixture-retry-000001')
assert core.command(body)['accepted'];core.shutdown_thread.join(2);assert len(calls)==2
core.command(body);assert len(calls)==2

# Unexpected preparation errors do not strand the low battery before Linux.
events=[]
def bad_prepare():raise RuntimeError('fixture-private-detail')
core=PowerCore(c,lambda:bus,prepare=bad_prepare,poweroff=lambda:events.append('poweroff'))
core.request_shutdown('battery');core.shutdown_thread.join(2)
assert events==['poweroff'] and core.phase=='poweroff-requested' and core.failure_stage=='prepare'

runner=Mock(return_value=None);request_poweroff(runner)
assert runner.call_args.args[0]==['/usr/bin/systemctl','--no-block','start','poweroff.target']
runner=Mock(side_effect=[subprocess.CalledProcessError(1,['fixture']),None]);request_poweroff(runner)
assert runner.call_count==2 and runner.call_args.args[0][-1]=='poweroff'

with tempfile.TemporaryDirectory(prefix='astro-power-report-') as tmp:
 p=Path(tmp);record_shutdown(dict(phase='failed',reason='battery',attempt=1,stage='poweroff',error='fixture',token='PRIVATE_FIXTURE'),p)
 assert previous_shutdown(p)['stage']=='poweroff'
 record_shutdown(dict(phase='poweroff-requested',reason='battery',attempt=2,stage=None,error=None),p)
 assert json.loads((p/'last-failure.json').read_text())['attempt']==1
 assert 'PRIVATE_FIXTURE' not in (p/'last-failure.json').read_text()
print('PASS automatic low-battery retry, persistent failure state, manual retry/idempotence, prepare fallback, restricted poweroff command, sanitized reports; NO hardware')
