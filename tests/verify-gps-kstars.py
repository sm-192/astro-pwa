"""Pure fixtures: no D-Bus, network or hardware."""
import sys
from pathlib import Path
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from gps_kstars import GPSSynchronizer, NativeObserver

site=dict(latitude=10., longitude=20., elevation=100., utc=1796169600000., fix=3, timeSource='gpsd')
gps=Mock();gps.observer_snapshot.return_value=dict(observer=site)
native=Mock(owner=':1.fixture');native.idle.return_value=True
safe=Mock(return_value=True);now=[10.]
sync=GPSSynchronizer(gps,SimpleNamespace(hold=lambda _:nullcontext()),safe,native=lambda:native,clock=lambda:now[0])
sync.tick();assert sync.snapshot()['state']=='synchronized';native.apply.assert_called_once()
sync.tick();native.apply.assert_called_once()  # GPS jitter does not reset time repeatedly.
safe.return_value=False;sync.tick();assert sync.snapshot()['state']=='waiting-idle'
safe.return_value=True;native.idle.return_value=False;sync.tick();assert sync.snapshot()['state']=='waiting-idle'
native.idle.return_value=True
for bad in [None,dict(site,fix=2),dict(site,timeSource='pi-clock'),dict(site,elevation=None),dict(site,latitude=float('nan'))]:
 gps.observer_snapshot.return_value=dict(observer=bad);sync.tick();assert sync.snapshot()['state']=='waiting-gps'
native.apply.assert_called_once()
gps.observer_snapshot.return_value=dict(observer=site);now[0]+=901
sync.tick();assert native.apply.call_count==2
native.owner=':1.new';sync.tick();assert native.apply.call_count==3
assert set(sync.snapshot())=={'state','source','automatic'}
# Exercise native adapter with typed fake D-Bus and timezone rollover.
adapter=object.__new__(NativeObserver);adapter.dbus=SimpleNamespace(Double=float,Int32=int)
adapter.root=Mock();adapter.root.setGPSLocation.return_value=True
adapter.location=lambda:dict(site,tz=-3)
adapter.idle=lambda:True;adapter.owner=':1.fixture';adapter.bus=Mock()
adapter.apply(site)
args=adapter.root.setLocalTime.call_args.args
assert args==(2026,12,1,21,0,0),args
adapter.bus.get_object.return_value.start.assert_called_once()
print('PASS GPS native guards, no-fix/2D/UTC, session deferral, throttling, owner changes, timezone rollover, private status')
