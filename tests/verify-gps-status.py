"""Pure satellite fixtures. Never opens gpsd, UART, INDI or hardware."""
import sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'integration'))
from gps_status import GPSMonitor, satellite_counts

connector = Mock(side_effect=AssertionError('real socket forbidden'))
m = GPSMonitor(authorized=lambda: False, connector=connector)
assert m.snapshot()['state'] == 'awaiting-authorization'
assert m.thread is None
connector.assert_not_called()

now = [100.0]
m = GPSMonitor(authorized=lambda: True, clock=lambda: now[0], connector=connector)
m.thread = Mock()
m.thread.is_alive.return_value = True  # Suppress worker for these pure fixtures.
assert m.snapshot()['state'] == 'unavailable'
m.connected = True
assert m.snapshot()['state'] == 'no-data'
sat = lambda prn, used: dict(PRN=prn, used=used)
m.ingest(dict(class_='SKY'))  # Malformed record ignored.
m.ingest({'class':'SKY','device':'fixture','satellites':[sat(1,True),sat(2,False),sat(3,True)]})
r = m.snapshot()
assert (r['state'],r['used'],r['visible'],r['fix']) == ('searching',2,3,None)
m.ingest({'class':'TPV','device':'fixture','mode':3,'lat':-10,'lon':30,'time':'private'})
assert m.snapshot()['state'] == 'fix'
assert 'latitude' not in str(m.snapshot()) and 'private' not in str(m.records)
before=m.records['fixture']['skyAt']
m.ingest({'class':'SKY','device':'fixture','hdop':1.2})
assert (m.snapshot()['used'],m.snapshot()['visible'])==(2,3)
assert m.records['fixture']['skyAt']==before
now[0] += 16
r = m.snapshot()
assert r['state'] == 'no-data' and r['used'] is None and r['fix'] is None
m.ingest({'class':'SKY','device':'fixture','satellites':[]})
assert (m.snapshot()['used'],m.snapshot()['visible']) == (0,0)
assert m.snapshot()['state'] == 'searching'  # Old fix cannot remain green.
m.ingest({'class':'TPV','device':'fixture','mode':3,'status':8})
assert m.snapshot()['state'] == 'searching'
m.ingest({'class':'SKY','device':'second','nSat':8,'uSat':4})
assert m.snapshot()['state'] == 'multiple-receivers'
m.connected = False
assert m.snapshot()['used'] is None
assert satellite_counts({'nSat':12,'uSat':8}) == (8,12)
assert satellite_counts({'nSat':2,'uSat':8}) == (None,None)
assert satellite_counts({'satellites':[{'PRN':1}]}) == (None,None)
assert satellite_counts({'satellites':[dict(gnssid=0,svid=1,sigid=0,used=False),dict(gnssid=0,svid=1,sigid=1,used=True)]}) == (1,1)
assert satellite_counts({'nSat':True,'uSat':False}) == (None,None)

# Observer: 2D never invents altitude; position/UTC stay out of count endpoint.
now[0]=200
m=GPSMonitor(authorized=lambda:True,clock=lambda:now[0],connector=connector)
m.thread=Mock();m.thread.is_alive.return_value=True;m.connected=True
m.ingest({'class':'SKY','device':'fixture','nSat':11,'uSat':3})
m.ingest({'class':'TPV','device':'fixture','mode':2,'lat':-10,'lon':30,'altMSL':800,'time':'2026-11-29T12:00:00Z'})
o=m.observer_snapshot()['observer']
assert o['latitude']==-10 and o['elevation'] is None and o['timeSource']=='pi-clock'
assert 'latitude' not in str(m.snapshot())
for i in range(3):
 now[0]=201+i
 m.ingest({'class':'TPV','device':'fixture','mode':3,'lat':-10,'lon':30,'altMSL':500,'altHAE':530,'time':f'2026-11-29T12:00:0{i}Z','leapseconds':18})
 if i<2:assert m.observer_snapshot()['observer']['timeSource']=='pi-clock'
o=m.observer_snapshot()['observer'];assert o['timeSource']=='gpsd' and o['elevation']==500 and o['heightEllipsoid']==530
now[0]=204
anchor=m.records['fixture']['gpsUTC']
m.ingest({'class':'TPV','device':'fixture','mode':3,'lat':-10,'lon':30,'time':'2026-11-29T12:00:02Z','leapseconds':18})
assert m.records['fixture']['gpsUTC']==anchor  # Duplicate epochs cannot refresh a frozen clock.
m.ingest({'class':'TPV','device':'fixture','mode':3,'lat':-10,'lon':30,'time':'2026-11-29T11:00:00Z','leapseconds':18})
assert m.observer_snapshot()['observer']['timeSource']=='pi-clock'
m.ingest({'class':'TPV','device':'fixture','mode':2,'lat':-10,'lon':30})
assert m.observer_snapshot()['observer']['elevation'] is None
m.ingest({'class':'TPV','device':'fixture','mode':2,'lat':91,'lon':30})
assert m.observer_snapshot()['observer'] is None
m.ingest({'class':'TPV','device':'fixture','mode':3,'lat':-10,'lon':30,'status':8})
assert m.observer_snapshot()['observer'] is None
m.ingest({'class':'TPV','device':'fixture','mode':2,'lat':-10,'lon':30})
now[0]+=16
assert m.observer_snapshot()['observer'] is None
m.connected=False;assert m.observer_snapshot()['observer'] is None

# Transport is fake too: fixed WATCH only, fragmented lines, reconnect cleanup.
allowed = [True]
class FakeSocket:
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def settimeout(self,value): assert value == 2
    def sendall(self,data): assert data == b'?WATCH={"enable":true,"json":true};\n'
    def recv(self,size):
        allowed[0] = False
        return b'{"class":"SKY","device":"fixture","satellites":[]}\n'
fake = Mock(return_value=FakeSocket())
m = GPSMonitor(authorized=lambda:allowed[0], connector=fake)
m._monitor()
fake.assert_called_once_with(('127.0.0.1',2947),timeout=2)
assert not m.connected and not m.records
print('PASS: authorization gate; unknown vs zero; fix/search; stale/disconnected; unique satellites; privacy; fixed fake transport')
