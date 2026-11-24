"""Offline object lookup; no arbitrary D-Bus calls or equipment commands."""
import math, re, xml.etree.ElementTree as ET
from ekos_readonly import Reader


def query_text(value):
    if not isinstance(value,str) or not 2 <= len(value.strip()) <= 80 or any(ord(c)<32 for c in value):
        raise ValueError('Invalid object query')
    return value.strip()


def finite(value,lo,hi):
    try:
        n=float(value)
        return n if math.isfinite(n) and lo<=n<=hi else None
    except (TypeError,ValueError):
        return None


def record(xml):
    if not isinstance(xml,str) or len(xml)>65536 or '<!DOCTYPE' in xml.upper() or '<!ENTITY' in xml.upper():
        raise ValueError('Invalid catalog XML')
    root=ET.fromstring(xml)
    if root.tag=='xml' and not len(root):return None
    if root.tag!='object':raise ValueError('Unknown catalog XML')
    def text(key,limit=160):
        value=root.findtext(key) or ''
        if len(value)>limit or any(ord(c)<32 for c in value):raise ValueError('Invalid object metadata')
        return value
    name=text('Name',80)
    if not name:raise ValueError('Missing object name')
    ra=finite(root.findtext('RA_J2000_Degrees'),0,360)
    dec=finite(root.findtext('Dec_J2000_Degrees'),-90,90)
    if ra is None or dec is None:raise ValueError('Missing J2000 coordinates')
    types={'Star':'star','Gaseous Nebula':'bn','Planetary Nebula':'pn','Open Cluster':'oc','Globular Cluster':'gc','Galaxy':'g'}
    return dict(id='KSTARS:'+name,designation=name,name=text('Long_Name') or name,
                aliases=list(dict.fromkeys(n for n in [name,text('Alt_Name')] if n)),
                ra=(ra%360)/15,dec=dec,type=types.get(text('Type'),'native'),
                magnitude=finite(root.findtext('Magnitude'),-30,40),size='',
                source='KStars',frame='J2000',catalog=text('Catalog'),constellation=text('Constellation'))


def lookup(query,reader=None):
    query=query_text(query)
    reader=reader or Reader();reader.begin();reader.bind(None)
    if reader.query('owner')!='true':raise ConnectionError('KStars unavailable')
    owner=reader.query('identity')
    if not owner:raise ConnectionError('KStars unavailable')
    reader.bind(owner)
    normalized=re.sub(r'^(M|NGC|IC)\s*0*(\d+)$',lambda m:m[1].upper()+' '+str(int(m[2])),query,flags=re.I)
    for name in dict.fromkeys([normalized,query,normalized.replace(' ','')]):
        # Both optional flags are FALSE: no online resolver and no DB writes.
        xml=reader._run([reader.owner,'/KStars','org.kde.kstars.getObjectDataXML',name,'false','false'],65536)
        if xml is None:raise ConnectionError('KStars did not respond')
        obj=record(xml)
        if obj:return obj
    return None
