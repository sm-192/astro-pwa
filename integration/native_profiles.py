"""Native local Ekos profiles. Mutations require a verified offline database."""
from contextlib import closing
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import re
import sqlite3
import subprocess
import threading
import time
import uuid
import xml.etree.ElementTree as ET

from camera_control import CameraError
from ekos_session import SessionBus, is_simulator
from power.client import shutting_down

ONSTEP = 'LX200 OnStep'
EMPTY = (None, '', '--')
DB = Path.home()/'.local/share/kstars/userdb.sqlite'
BACKUPS = Path(__file__).resolve().parents[1]/'backups'


def check(condition, code='invalid-profile'):
    if not condition:
        raise CameraError(code)


@lru_cache(maxsize=1)
def installed_ccds():
    labels = {}
    for path in Path('/usr/share/indi').glob('*.xml'):
        try:
            tree = ET.parse(path)
        except (ET.ParseError, OSError):
            continue
        for group in tree.iter('devGroup'):
            if group.get('group') != 'CCDs':
                continue
            for device in group.findall('device'):
                label = device.get('label', '')
                binary = device.findtext('driver', '').strip()
                if label and re.fullmatch(r'indi_[A-Za-z0-9_]+', binary) and not is_simulator(label+binary):
                    labels[label] = binary
    return labels


def clean(value, limit=80):
    check(isinstance(value,str) and 0 < len(value) <= limit and value == value.strip()
          and value not in EMPTY and value.isprintable() and not is_simulator(value)
          and not any(x in value for x in '<>/\\'))
    return value


def read_catalog(c, ccds):
    items = []
    for row in c.execute('SELECT id,name,host,port,autoconnect,scripts,remotedrivers,driversource,indiwebmanagerport FROM profile ORDER BY name'):
        pid, name, host, port, auto, scripts, remote, source, manager = row
        drivers = list(c.execute('SELECT role,label FROM driver WHERE profile=? ORDER BY id',(pid,)))
        cameras = [label for role,label in drivers if role in ('CCD','CCDs')]
        mount = ('Telescopes',ONSTEP) in drivers
        safe = (host in (None,'','localhost','127.0.0.1') and (not host or port == 7624)
                and not manager and source=='system' and scripts in (None,'','NULL')
                and remote in (None,'','NULL') and not is_simulator(name)
                and len(cameras)<=1 and (cameras or mount)
                and all((role in ('CCD','CCDs') and label in ccds) or
                        (role=='Telescopes' and label==ONSTEP) or
                        (role=='Auxiliary' and label in ('GPSD','SkySafari')) for role,label in drivers))
        settings = c.execute('SELECT settings FROM profilesettings WHERE profile=?',(pid,)).fetchall()
        try:
            prefs = json.loads(settings[0][0]) if settings else {}
            if not isinstance(prefs,dict) or len(settings)>1:
                raise ValueError()
        except (TypeError,ValueError):
            safe=False
            prefs={}
        trains=[]
        for t in c.execute('SELECT id,name,camera,mount,focuser,rotator,scope,dustcap,lightbox,filterwheel,guider FROM opticaltrains WHERE profile=? ORDER BY id',(pid,)):
            if any(x not in (*EMPTY,ONSTEP) for x in (*t[3:6],t[10])) or any(x not in EMPTY for x in t[7:10]):
                safe=False
            trains.append(dict(id=t[0],name=t[1],camera=t[2] if t[2] not in EMPTY else '',
                               focus=t[4]==ONSTEP,rotator=t[5]==ONSTEP,scope=t[6] or '--'))
        if not safe:
            items.append(dict(id=pid,name=name,editable=False))
            continue
        items.append(dict(id=pid,name=name,editable=True,shared=bool(host),auto=bool(auto),
                          ccd=cameras[0] if cameras else '',mount=mount,
                          gps=('Auxiliary','GPSD') in drivers,sky=('Auxiliary','SkySafari') in drivers,
                          primary=prefs.get('0'),trains=trains))
    revision=hashlib.sha256(json.dumps(items,sort_keys=True).encode()).hexdigest()
    scopes=sorted({t['scope'] for p in items for t in p.get('trains',[]) if t['scope'] not in EMPTY})
    return dict(items=items,revision=revision,ccds=sorted(ccds),scopes=scopes)


class ProfileStore:
    def __init__(self,path=DB,backups=BACKUPS,ccds=None):
        self.path,self.backups=path,backups
        self.ccds=installed_ccds() if ccds is None else ccds

    def connect(self,mode):
        check(self.path.is_file() and not self.path.is_symlink(),'profiles-unavailable')
        return sqlite3.connect(self.path.resolve().as_uri()+'?mode='+mode,uri=True,timeout=3)

    def catalog(self):
        with closing(self.connect('ro')) as c:
            c.execute('BEGIN')
            return read_catalog(c,self.ccds)

    def backup(self):
        folder=self.backups/('ekos-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])
        folder.mkdir(mode=0o700,parents=True)
        file=folder/'userdb.sqlite'
        file.touch(mode=0o600,exist_ok=False)
        with closing(self.connect('ro')) as source,closing(sqlite3.connect(file)) as dest:
            source.backup(dest)
            check(dest.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'profile-backup-failed')

    def change(self,body,preview=False):
        with closing(sqlite3.connect(':memory:') if preview else self.connect('rw')) as c:
            if preview:
                with closing(self.connect('ro')) as source:source.backup(c)
            c.execute('PRAGMA foreign_keys=ON')
            c.execute('BEGIN IMMEDIATE')
            catalog=read_catalog(c,self.ccds)
            check(body.get('revision')==catalog['revision'],'profiles-changed')
            op=body.get('operation')
            check(op in ('create','edit','delete','select') and type(body.get('id')) is int)
            pid=body['id']
            old=next((p for p in catalog['items'] if p['id']==pid),None)
            check((op=='create' and pid==0) or (op!='create' and old and old['editable']),'profile-protected')
            if op=='select':
                check(body.get('name')==old['name'] and old['shared'] and not old['auto'])
                return dict(ok=True,id=pid,name=old['name'],deleted=False)
            if op=='delete':
                check(body.get('name')==old['name'])
                check(sum(1 for p in catalog['items'] if p['editable'])>1,'last-profile')
                for table in ('opticaltrainsettings','opticaltraindevices'):
                    c.execute('DELETE FROM '+table+' WHERE opticaltrain IN (SELECT id FROM opticaltrains WHERE profile=?)',(pid,))
                c.execute('DELETE FROM effectivefov WHERE Profile=?',(old['name'],))
                for table in ('driver','profilesettings','opticaltrains'):
                    c.execute('DELETE FROM '+table+' WHERE profile=?',(pid,))
                c.execute('DELETE FROM profile WHERE id=?',(pid,))
                name=old['name']
            else:
                pid,name=self.save(c,catalog,old,body.get('profile'))
            check(c.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'profile-database-error')
            if preview:
                c.rollback()
            else:
                self.backup()
                c.commit()
            return dict(ok=True,id=pid,name=name,deleted=op=='delete')

    def save(self,c,catalog,old,v):
        check(isinstance(v,dict) and set(v)==set('name mount gps sky ccd camera train scope focus rotator'.split()))
        check(all(type(v[k]) is bool for k in ('mount','gps','sky','focus','rotator')))
        name=clean(v['name'])
        check(not any(p['name'].casefold()==name.casefold() and p!=old for p in catalog['items']),'duplicate-profile')
        check(type(v['train']) is int and isinstance(v['ccd'],str))
        check(v['mount'] or not any(v[k] for k in ('gps','sky','focus','rotator')))
        check(v['mount'] or v['ccd'])
        check(v['scope'] in ['--',*catalog['scopes']])
        if v['ccd']:
            check(v['ccd'] in self.ccds,'invalid-camera')
            camera=clean(v['camera'],96)
        else:
            check(not v['camera'])
            camera='--'
        if old:
            pid=old['id']
            if len(old['trains'])>1:
                check(old['mount']==v['mount'] and old['ccd']==v['ccd'],'multi-train-driver')
            c.execute("UPDATE profile SET name=?,host='localhost',port=7624,autoconnect=0,portselector=0 WHERE id=?",(name,pid))
            c.execute('UPDATE effectivefov SET Profile=? WHERE Profile=?',(name,old['name']))
            c.execute('DELETE FROM driver WHERE profile=?',(pid,))
        else:
            pid=c.execute("INSERT INTO profile(name,host,port,autoconnect,portselector) VALUES(?,'localhost',7624,0,0)",(name,)).lastrowid
        drivers=[]
        for key,role,label in [('gps','Auxiliary','GPSD'),('sky','Auxiliary','SkySafari'),
                               ('ccd','CCDs',v['ccd']),('mount','Telescopes',ONSTEP)]:
            if v[key]:drivers.append((pid,role,label))
        c.executemany('INSERT INTO driver(profile,role,label) VALUES(?,?,?)',drivers)
        mount=ONSTEP if v['mount'] else '--'
        fields=(camera,mount,ONSTEP if v['focus'] else '--',ONSTEP if v['rotator'] else '--',v['scope'])
        if old and old['trains']:
            tid=v['train']
            train=next((t for t in old['trains'] if t['id']==tid),None)
            check(train,'invalid-train')
            c.execute('UPDATE opticaltrains SET camera=?,mount=?,focuser=?,rotator=?,scope=? WHERE profile=? AND id=?',
                      (*fields,pid,tid))
            if not v['mount']:c.execute("UPDATE opticaltrains SET guider='--' WHERE id=?",(tid,))
            if train['scope']!=v['scope'] or train['camera']!=v['camera']:
                c.execute('DELETE FROM effectivefov WHERE Profile=? AND Train=?',(name,train['name']))
        else:
            check(v['train']==0)
            tid=c.execute("INSERT INTO opticaltrains(camera,mount,focuser,rotator,scope,guider,profile,name,dustcap,lightbox,filterwheel) VALUES(?,?,?,?,?,?,?,'Primary','--','--','--')",
                          (*fields,mount,pid)).lastrowid
        row=c.execute('SELECT settings FROM profilesettings WHERE profile=?',(pid,)).fetchone()
        prefs=json.loads(row[0]) if row else {}
        prefs.update({str(i):tid for i in range(7)})
        blob=json.dumps(prefs,separators=(',',':')).encode()
        if row:c.execute('UPDATE profilesettings SET settings=? WHERE profile=?',(blob,pid))
        else:c.execute('INSERT INTO profilesettings(settings,profile) VALUES(?,?)',(blob,pid))
        return pid,name


class ProfileEditor:
    unit='kstars-ekos.service'

    def __init__(self,gate,session,idle,store=None):
        self.gate,self.session,self.idle=gate,session,idle
        self.store=store or ProfileStore()
        self.lock=threading.Lock()
        self.seen={}

    def system(self,verb):
        result=subprocess.run(['systemctl','--user',verb,self.unit],timeout=35,capture_output=True)
        return result.returncode==0

    def guard(self):
        from gps_kstars import NativeObserver
        from power.indi import inventory
        check(self.idle() and not self.session.camera.arm and not self.session.mount.arm
              and not self.session.camera.run,'equipment-operation-active')
        b=SessionBus();b.bind()
        state=int(b.prop('/KStars/Ekos','org.kde.kstars.Ekos','ekosStatus'))
        check(state in (0,2),'equipment-operation-active')
        check(b.prop('/KStars/Ekos/Scheduler','org.kde.kstars.Ekos.Scheduler','status')=='0','scheduler-not-idle')
        if state==2:
            record=b.active_camera_record(self.session.profile_reader())
            # Never close an Ekos-managed INDI server or unknown external queue.
            if record['expectedCamera']:
                with self.session.camera.lock:
                    cam=self.session.camera
                    cam.ready(record['expectedCamera'])
                    check(cam.bus.owner==b.owner and cam.bus.capture('getJobCount')=='0','equipment-operation-active')
            observer=NativeObserver()
            check(observer.owner==b.owner,'session-ownership-lost')
            if not observer.idle():
                if not record['attachOnly']:b.verify_attached_mount(camera=True)
                check(observer.idle(manual_camera_train=True),'equipment-operation-active')
        vectors=inventory(wait_seconds=1)
        check(vectors,'equipment-operation-active')
        for (name,group),v in vectors.items():
            if group in ('CCD_VIDEO_STREAM','CCD_EXPOSURE','TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE',
                         'EQUATORIAL_EOD_COORD','TELESCOPE_HOME','TELESCOPE_PARK','ABS_FOCUS_POSITION',
                         'REL_FOCUS_POSITION','ABS_ROTATOR_ANGLE','TELESCOPE_TRACK_STATE'):
                check(v['state'] in ('Ok','Idle'),'equipment-operation-active')
                for key in ('STREAM_ON','MOTION_NORTH','MOTION_SOUTH','MOTION_EAST','MOTION_WEST','TRACK_ON'):
                    check(v['values'].get(key,'Off')=='Off','equipment-operation-active')
        check(self.idle() and not shutting_down() and self.system('is-active'),'equipment-operation-active')
        return b.owner

    def command(self,body):
        check(isinstance(body,dict) and body.get('confirmRestart') is True,'restart-confirmation-required')
        key=body.get('requestId')
        check(isinstance(key,str) and re.fullmatch('[a-zA-Z0-9-]{16,80}',key))
        check(set(body)=={'requestId','confirmRestart','revision','id','operation',
                          'name' if body.get('operation') in ('delete','select') else 'profile'})
        with self.lock:
            if key in self.seen:
                prior,result=self.seen[key]
                check(prior==body and result is not None,'request-id-reused')
                return result
            with self.gate.hold('profile-editor'):
                self.store.change(body,preview=True)
                old=self.guard()
                self.seen[key]=(body,None)
                if len(self.seen)>128:self.seen.pop(next(iter(self.seen)))
                stopped=False
                try:
                    check(self.system('stop'),'profile-stop-failed')
                    stopped=True
                    import dbus
                    check(not dbus.SessionBus().name_has_owner('org.kde.kstars'),'profile-stop-failed')
                    check(not shutting_down(),'system-shutting-down')
                    result=self.store.change(body)
                finally:
                    if stopped and not shutting_down():
                        check(self.system('start'),'profile-reload-failed')
                with self.session.lock:
                    self.session.owned=self.session.selected=self.session.record=None
                    self.session.state='idle';self.session.error=None
                result['loaded']=False
                for _ in range(40):
                    if shutting_down():break
                    time.sleep(.5)
                    try:
                        bus=SessionBus();bus.bind()
                        if bus.owner==old:continue
                        names=bus.manager('getProfiles').splitlines()
                        if names and (result['name'] in names)!=result['deleted']:
                            result['loaded']=True
                            break
                    except CameraError:pass
                self.seen[key]=(body,result)
                return result
