"""Driver-selection fixtures; no real FIFO, process killing or INDI writes."""
from pathlib import Path
import sys,tempfile,threading,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import onstep_priority as s
old=dict(pid=123,command='indi_lx200_OnStep',exe='/usr/bin/indi_lx200generic')
new=dict(pid=456,command=str(s.BINARY),exe=str(s.BINARY))
def vectors(connected='Off',busy=False):
 return {('M','DRIVER_INFO'):dict(values={'DRIVER_EXEC':'indi_lx200_OnStep'}),('M','CONNECTION'):dict(values={'CONNECT':connected}),('C','CCD_EXPOSURE'):dict(state='Busy' if busy else 'Idle',values={})}
with patch.object(s,'processes',return_value=[old]),patch.object(s,'inventory',return_value=vectors('On')),patch.object(s,'fifo') as f:
 assert s.select_driver(s.BINARY,s.LEGACY)=='waiting-disconnected-idle';f.assert_not_called()
with patch.object(s,'processes',return_value=[old]),patch.object(s,'inventory',return_value=vectors(busy=True)),patch.object(s,'fifo') as f:
 assert s.select_driver(s.BINARY,s.LEGACY)=='waiting-disconnected-idle';f.assert_not_called()
with patch.object(s,'processes',side_effect=[[old],[],[new]]),patch.object(s,'inventory',return_value=vectors()),patch.object(s,'fifo') as f:
 assert s.select_driver(s.BINARY,s.LEGACY)=='activated-disconnected'
 assert [x.args[0] for x in f.call_args_list]==['stop indi_lx200_OnStep','start '+str(s.BINARY)]
with patch.object(s,'processes',return_value=[]),patch.object(s,'fifo') as f:
 assert s.select_driver(s.BINARY,s.LEGACY)=='waiting-single-onstep';f.assert_not_called()
with tempfile.TemporaryDirectory(prefix='astro-selector-lock-') as tmp,patch.object(s,'LOCKFILE',Path(tmp)/'lock'):
 active=[0];peak=[0]
 def select_once():
  with s.activation_lock():
   active[0]+=1;peak[0]=max(peak[0],active[0]);time.sleep(.03);active[0]-=1
 threads=[threading.Thread(target=select_once) for _ in range(3)]
 for thread in threads:thread.start()
 for thread in threads:thread.join()
 assert peak[0]==1
print('PASS selector: disconnected-only replacement, camera/motion guards, only named driver, no start when profile absent; NO hardware')
