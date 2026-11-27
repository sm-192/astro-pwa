"""Small private session reference. Loading it never adopts or controls a queue."""
from pathlib import Path
import json,math,os,re,secrets,stat


def boot_id():
    try:return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:return None


def valid(record):
    try:
        r=record['run'];s=r['settings']
        if not (type(record['version']) is int and record['version']==1 and record['stage'] in ['prepared','started','cleared']):return False
        if not (record['boot'] is None or re.fullmatch(r'[a-f0-9-]{36}',record['boot'])):return False
        if record.get('busId') is not None and not re.fullmatch(r'[a-f0-9]{32}',record['busId']):return False
        if not (type(record['restoreBulb']) is bool):return False
        if not (re.fullmatch(r':\d+\.\d+',r['owner'])):return False
        if not (isinstance(r['camera'],str) and 0<len(r['camera'])<=96 and not any(ord(c)<32 for c in r['camera'])):return False
        if not (re.fullmatch(r'\d{8}-\d{6}-[a-f0-9]{6}',r['id']) and re.fullmatch(r'\d{8}',r['date'])):return False
        if not (type(s['quantity']) is int and 1<=s['quantity']<=999):return False
        if not (type(s['exposure']) in [int,float] and math.isfinite(s['exposure']) and 0<s['exposure']<=3600):return False
        if not (s['frameType'] in ['LIGHT','DARK','FLAT','BIAS'] and s['encoding'] in ['Native','FITS']):return False
        if not (re.fullmatch(r'[a-z0-9-]{1,64}',s['target']) and s['camera']==r['camera']):return False
        if not (type(s['separateFolders']) is bool):return False
        if s.get('isoIndex') is not None and not (type(s['isoIndex']) is int and 0<=s['isoIndex']<128):return False
        if s.get('formatId') is not None and not re.fullmatch(r'[\w.-]{1,96}',s['formatId']):return False
        for key in ['gain','offset']:
            value=s.get(key)
            if value is not None and not (type(value) in [int,float] and math.isfinite(value) and -1e6<=value<=1e9):return False
        parts=[s['target']+'_'+r['date']]+([s['frameType'].lower()] if s['separateFolders'] else [])+[r['id']]
        if not (r['relative']=='/'.join(parts)):return False
        if not (r['prefix']==s['frameType'].lower()+'-'+s['target']+'-'+r['date']+'-'+r['id'][9:]):return False
        if not (r['placeholder']=='/'+r['prefix']+'-%s4'):return False
        train=r.get('train')
        if not (train is None or isinstance(train,str) and 0<len(train)<=96 and not any(ord(c)<32 for c in train)):return False
        if not (record['stage']!='started' or train is not None):return False
        return True
    except (KeyError,TypeError,ValueError,AssertionError):return False


class SessionJournal:
    def __init__(self,root):
        self.path=Path(root)/'.astroberry-session.json';self.boot=boot_id();self.error=False
        self.record=self.load()

    def load(self):
        try:
            fd=os.open(self.path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
            with os.fdopen(fd,'rb') as source:
                info=os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size>65536:raise ValueError()
                data=json.loads(source.read(65537))
            if not valid(data):raise ValueError()
            return data
        except FileNotFoundError:return None
        except (OSError,ValueError,UnicodeError):self.error=True;return None

    def save(self,run,stage,restore_bulb,bus_id=None):
        fields=['owner','camera','id','settings','placeholder','prefix','date','relative','train']
        record=dict(version=1,boot=self.boot,busId=bus_id,stage=stage,restoreBulb=bool(restore_bulb),run={k:run.get(k) for k in fields})
        if not valid(record):raise ValueError('session-record-invalid')
        data=json.dumps(record,ensure_ascii=True,allow_nan=False).encode()
        if len(data)>65536:raise ValueError('session-record-invalid')
        temporary=self.path.with_name('.astroberry-session-'+secrets.token_hex(8)+'.tmp')
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as output:output.write(data);output.flush();os.fsync(output.fileno())
            os.replace(temporary,self.path)
            if os.name=='posix':
                directory=os.open(self.path.parent,os.O_RDONLY|os.O_DIRECTORY)
                try:os.fsync(directory)
                finally:os.close(directory)
            self.record=json.loads(data);self.error=False
        finally:
            if temporary.exists():temporary.unlink()
