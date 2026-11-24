"""Offline lookup validation without a running KStars or hardware."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import kstars_catalog as c

XML='<object><Name>M 42</Name><Long_Name>Orion</Long_Name><Type>Gaseous Nebula</Type><RA_Degrees>84.15</RA_Degrees><Dec_Degrees>-5.36</Dec_Degrees><RA_J2000_Degrees>83.8187</RA_J2000_Degrees><Dec_J2000_Degrees>-5.38967</Dec_J2000_Degrees><Magnitude>4</Magnitude></object>'
class Fake:
    owner=None
    def begin(self):pass
    def bind(self,value):self.owner=value
    def query(self,key):return {'owner':'true','identity':':1.9'}[key]
    def _run(self,args,limit):
        assert args[0]==':1.9' and args[2]=='org.kde.kstars.getObjectDataXML'
        assert args[-2:]==['false','false']
        assert args[3]=='M 42'
        return XML
obj=c.lookup('m0042',Fake());assert abs(obj['ra']-83.8187/15)<1e-10
assert obj['dec']==-5.38967 and obj['frame']=='J2000' and obj['type']=='bn'
assert c.record('<xml/>') is None
assert c.record(XML.replace('<Magnitude>4','<Magnitude>99.9'))['magnitude'] is None
for invalid in ['','x','x'*81,'M42\n']:
    try:c.query_text(invalid)
    except ValueError:pass
    else:raise AssertionError('Invalid query accepted')
for invalid in [XML.replace('83.8187','nan'),XML.replace('-5.38967','-100'),'<object/>','<!DOCTYPE object><object/>']:
    try:c.record(invalid)
    except ValueError:pass
    else:raise AssertionError('Invalid XML metadata accepted')
print('PASS: native offline flags, exact-name normalization, explicit J2000 vs EOD, bounded query and XML validation')
