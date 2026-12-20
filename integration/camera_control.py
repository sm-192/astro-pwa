"""Camera-only Ekos command adapter. No mount/focus/rotator or generic RPC.

Definitions are read from the local INDI server; images are saved by Ekos,
not by the HTTP handler. Merely opening/refreshing this adapter is read-only.
"""
from pathlib import Path
from datetime import datetime
import hashlib
import json
import math
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
import sqlite3
from contextlib import closing
from fractions import Fraction
from camera_live import LiveReceiver
from camera_state import SessionJournal

SERVICE = 'org.kde.kstars'
CAPTURE = 'org.kde.kstars.Ekos.Capture'
GET = 'org.freedesktop.DBus.Properties.Get'
FRAME_TYPES = {'LIGHT': 'Light', 'DARK': 'Dark', 'FLAT': 'Flat', 'BIAS': 'Bias'}
FRAME_ENUM = {'LIGHT': 0, 'BIAS': 1, 'DARK': 2, 'FLAT': 3}
VECTORS = {'CONNECTION', 'CCD_EXPOSURE', 'CCD_INFO', 'CCD_FRAME_TYPE',
           'CCD_ISO', 'CCD_CAPTURE_FORMAT', 'CCD_TRANSFER_FORMAT','CCD_VIDEO_STREAM',
           'CCD_GAIN','CCD_OFFSET','CCD_CONTROLS','CCD_CAPTURE_TARGET','CCD_FORCE_BLOB','CCD_EXPOSURE_PRESETS','eoszoom','LIMITS','CCD_STREAM_ENCODER'}


class CameraError(Exception):
    def __init__(self, code, status=409):
        super().__init__(code)
        self.code, self.status = code, status


def slug(value, fallback='sem-alvo'):
    if not isinstance(value, str) or len(value) > 120 or any(ord(c) < 32 for c in value):
        raise CameraError('invalid-target', 400)
    value = unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower()
    designation = re.fullmatch(r'(m|ngc|ic)[\s_-]*(\d+)', value.strip())
    if designation:
        return (designation[1] + str(int(designation[2])))[:64]
    return re.sub(r'[^a-z0-9]+', '-', value).strip('-')[:64] or fallback


def finite(value, lo, hi):
    if isinstance(value, bool):
        raise ValueError()
    n = float(value)
    if not math.isfinite(n) or not lo <= n <= hi:
        raise ValueError()
    return n


def require_real_device(bus,name,props):
    binary=''
    if re.search(r'simulator|simulador',name,re.I):raise CameraError('simulator-not-allowed')
    if name+'.DRIVER_INFO.DRIVER_EXEC' in props:
        binary=bus.indi('getText',name,'DRIVER_INFO','DRIVER_EXEC')
        if re.search(r'simulator|simulador',binary,re.I):raise CameraError('simulator-not-allowed')
    if name+'.SIMULATION.ENABLE' in props and bus.indi('getSwitch',name,'SIMULATION','ENABLE')=='On':raise CameraError('simulator-not-allowed')
    return Path(binary).name


class Bus:
    def __init__(self):
        self.executable = shutil.which('qdbus6')
        self.owner = None
        self.deadline = None

    def _run(self, args):
        if not self.executable:
            raise CameraError('dbus-unavailable', 503)
        remaining = 3 if self.deadline is None else min(3, self.deadline - time.monotonic())
        if remaining <= .05:
            raise CameraError('ekos-response-uncertain', 503)
        try:
            r = subprocess.run([self.executable, '--session', *args], capture_output=True,
                               text=True, timeout=remaining, check=False)
            if r.returncode or len(r.stdout) > 262144:
                raise CameraError('ekos-unavailable', 503)
            return r.stdout.strip()
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            raise CameraError('ekos-response-uncertain', 503) from None

    def bind(self):
        # Never address the activatable name with a hardware call.
        self.deadline = time.monotonic() + 8
        if self._run(['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.NameHasOwner', SERVICE]) != 'true':
            raise CameraError('kstars-unavailable', 503)
        owner = self._run(['org.freedesktop.DBus', '/', 'org.freedesktop.DBus.GetNameOwner', SERVICE])
        if not re.fullmatch(r':\d+\.\d+', owner):
            raise CameraError('kstars-unavailable', 503)
        self.owner = owner

    def prop(self, module, interface, name):
        return self._run([self.owner, module, GET, interface, name])

    def session_identity(self):
        value=self._run(['org.freedesktop.DBus','/','org.freedesktop.DBus.GetId'])
        if not re.fullmatch(r'[a-f0-9]{32}',value):raise CameraError('dbus-unavailable',503)
        return value

    def indi(self, method, *args):
        if method not in ['getDevices', 'getProperties', 'getSwitch','getText']:
            raise CameraError('method-denied', 400)
        if method=='getText' and (len(args)!=3 or args[1:]!=('DRIVER_INFO','DRIVER_EXEC')):raise CameraError('method-denied',400)
        return self._run([self.owner, '/KStars/INDI', 'org.kde.kstars.INDI.' + method, *map(str, args)])

    def active_capture_trains(self):
        root='/KStars/Ekos/OpticalTrain'
        tree=ET.fromstring(self._run([self.owner,root,'org.freedesktop.DBus.Introspectable.Introspect']))
        children=[n.get('name','') for n in tree.findall('node')]
        if len(children)>64 or any(not n.isascii() or not n.isdigit() for n in children):
            raise CameraError('capture-train-unavailable')
        rows=[]
        for child in children:
            values=[self.prop(root+'/'+child,'org.kde.kstars.Ekos.OpticalTrain',k) for k in ['name','camera']]
            if values[0] and values[1] not in ['', '--']:
                rows.append(tuple(values))
        return rows

    def capture(self, method, *args):
        if method not in ['camera', 'getJobCount', 'getActiveJobID', 'getJobImageCount',
                          'getJobImageProgress', 'getJobExposureDuration', 'getJobExposureProgress',
                          'getJobFrameType', 'getJobPlaceholderFormat', 'getSequenceQueueStatus',
                          'loadSequenceQueue', 'start', 'pause', 'abort', 'toggleSequence','toggleVideo','clearSequenceQueue']:
            raise CameraError('method-denied', 400)
        if method == 'camera':
            if getattr(self, '_camera_method', (None, None))[0] != self.owner or not getattr(self, '_camera_method', (None, None))[1]:
                self.contract()
            method = self._camera_method[1]
            if method=='mainCameraDeviceName':
                # This native getter can dereference a missing camera before train setup.
                # findCameraPosition(..., false) only looks up existing widgets.
                try:
                    candidates=self.active_capture_trains()
                    valid=False
                    for train,camera in candidates:
                        if camera not in getattr(self,'_connected_cameras',[]):continue
                        if self.indi('getSwitch',camera,'CONNECTION','CONNECT')!='On':continue
                        if self._run([self.owner,'/KStars/Ekos/Capture',CAPTURE+'.findCameraPosition',train,'false'])=='0':valid=True;break
                    if not valid:raise CameraError('capture-train-unavailable')
                except (sqlite3.Error,OSError):raise CameraError('capture-train-unavailable') from None
        return self._run([self.owner, '/KStars/Ekos/Capture', CAPTURE + '.' + method, *map(str, args)])

    def disable_force_bulb(self, camera):
        return self.set_force_bulb(camera,False)

    def verify_recovery_train(self,camera,train):
        # Read-only lookup; never initializes a train or edits the native DB.
        try:
            db=Path.home()/'.local/share/kstars/userdb.sqlite'
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as connection:
                row=connection.execute('SELECT camera FROM opticaltrains WHERE name=?',(train,)).fetchall()
            return len(row)==1 and row[0][0]==camera and self._run([self.owner,'/KStars/Ekos/Capture',CAPTURE+'.findCameraPosition',train,'false'])=='0'
        except (sqlite3.Error,OSError):return False

    def preview_fps(self,camera,value=None):
        if camera not in getattr(self,'_connected_cameras',[]):raise CameraError('invalid-camera')
        def call(method,*args):return self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*map(str,args)])
        if value is not None:
            try:value=finite(value,1,120)
            except (TypeError,ValueError):raise CameraError('camera-setting-unconfirmed') from None
            if call('setNumber',camera,'LIMITS','LIMITS_PREVIEW_FPS',value)!='true' or call('sendProperty',camera,'LIMITS')!='true':raise CameraError('camera-setting-unconfirmed')
        try:current=finite(call('getNumber',camera,'LIMITS','LIMITS_PREVIEW_FPS'),1,120)
        except (TypeError,ValueError):raise CameraError('camera-setting-unconfirmed') from None
        return dict(value=current,state=call('getPropertyState',camera,'LIMITS'))

    def live_encoder(self,camera,value=None):
        if camera not in getattr(self,'_connected_cameras',[]):raise CameraError('invalid-camera')
        def call(method,*args):return self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*map(str,args)])
        if value is not None:
            if value not in ['RAW','MJPEG']:raise CameraError('camera-setting-unconfirmed')
            if call('setSwitch',camera,'CCD_STREAM_ENCODER',value,'On')!='true' or call('sendProperty',camera,'CCD_STREAM_ENCODER')!='true':raise CameraError('camera-setting-unconfirmed')
        selected=next((name for name in ['RAW','MJPEG'] if call('getSwitch',camera,'CCD_STREAM_ENCODER',name)=='On'),None)
        return dict(value=selected,state=call('getPropertyState',camera,'CCD_STREAM_ENCODER'))

    def live_zoom(self,camera,value=None):
        if camera not in getattr(self,'_connected_cameras',[]):raise CameraError('invalid-camera')
        def call(method,*args):return self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*map(str,args)])
        if value is not None:
            if type(value) is not int or value not in [1,5,10]:raise CameraError('invalid-live-zoom',400)
            if call('setText',camera,'eoszoom','eoszoom',value)!='true' or call('sendProperty',camera,'eoszoom')!='true':
                raise CameraError('live-zoom-unconfirmed')
        return dict(value=call('getText',camera,'eoszoom','eoszoom'),state=call('getPropertyState',camera,'eoszoom'))

    def enable_force_bulb(self, camera):
        return self.set_force_bulb(camera,True)

    def set_force_bulb(self, camera, enabled):
        if camera not in getattr(self,'_connected_cameras',[]):raise CameraError('invalid-camera')
        # Fixed camera-only setting. Never an arbitrary property/RPC from HTTP.
        # KStars resets a OneOfMany vector when selecting an element On.
        # Setting the other element Off is rejected by some versions.
        for method,args in [('setSwitch',(camera,'CCD_FORCE_BLOB','On' if enabled else 'Off','On')),('sendProperty',(camera,'CCD_FORCE_BLOB'))]:
            if self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*args])!='true':raise CameraError('camera-setting-unconfirmed')

    def reconnect_camera(self,camera):
        if camera not in getattr(self,'_connected_cameras',[]):raise CameraError('invalid-camera')
        owner=self.owner
        for element,connected in [('DISCONNECT',False),('CONNECT',True)]:
            self.bind()
            if self.owner!=owner:raise CameraError('capture-ownership-lost')
            for method,args in [('setSwitch',(camera,'CONNECTION',element,'On')),('sendProperty',(camera,'CONNECTION'))]:
                if self._run([self.owner,'/KStars/INDI','org.kde.kstars.INDI.'+method,*args])!='true':raise CameraError('camera-connection-failed')
            deadline=time.monotonic()+5
            while True:
                props=self.indi('getProperties',camera).splitlines()
                exposure=camera+'.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' in props
                switch=self.indi('getSwitch',camera,'CONNECTION','CONNECT')=='On'
                if switch==connected and exposure==connected:break
                if time.monotonic()>=deadline:raise CameraError('camera-connection-failed')
                time.sleep(.1)

    def contract(self, live=False):
        raw = self._run([self.owner, '/KStars/Ekos/Capture', 'org.freedesktop.DBus.Introspectable.Introspect'])
        root = ET.fromstring(raw)
        names={m.get('name') for i in root.findall('interface') if i.get('name')==CAPTURE for m in i.findall('method')}
        camera_method='mainCameraDeviceName' if 'mainCameraDeviceName' in names else 'camera'
        required = {camera_method: '', 'loadSequenceQueue': 'ssbs', 'start': 's', 'abort': 's',
                    'pause': '', 'toggleSequence': '', 'getJobCount': '', 'getJobImageCount': 'i',
                    'getJobImageProgress': 'i', 'getJobExposureDuration': 'i',
                    'getJobExposureProgress': 'i', 'getJobFrameType': 'i',
                    'getJobPlaceholderFormat': '', 'getSequenceQueueStatus': ''}
        if live:required['toggleVideo']='b'
        if camera_method=='mainCameraDeviceName':required['findCameraPosition']='sb'
        # Qt exports overloads for default arguments; accept only the full signature.
        for name, signature in required.items():
            if not any(m.get('name') == name and ''.join(a.get('type', '') for a in m.findall('arg')
                       if a.get('direction', 'in') == 'in') == signature
                       for i in root.findall('interface') if i.get('name') == CAPTURE for m in i.findall('method')):
                raise CameraError('capture-contract-unsupported', 503)
        self._camera_method=(self.owner,camera_method)


def read_definitions(device):
    """Read-only XML, local server only. Never subscribes to images/BLOBs."""
    parser = ET.XMLPullParser(['end'])
    parser.feed('<stream>')
    request = ET.tostring(ET.Element('getProperties', version='1.7', device=device))
    vectors, total, tail = {}, 0, b''
    deadline = time.monotonic() + 2
    try:
        with socket.create_connection(('127.0.0.1', 7624), timeout=1) as conn:
            conn.settimeout(.25)
            conn.sendall(request)
            while time.monotonic() < deadline:
                try:
                    chunk = conn.recv(32768)
                except socket.timeout:
                    if 'CCD_EXPOSURE' in vectors:
                        break
                    continue
                if not chunk:
                    break
                total += len(chunk)
                probe = tail + chunk
                if total > 2 * 1024 * 1024 or b'<!DOCTYPE' in probe.upper() or b'<!ENTITY' in probe.upper():
                    raise CameraError('indi-definitions-invalid', 502)
                tail = probe[-16:]
                parser.feed(chunk)
                for _, el in parser.read_events():
                    if el.tag in ['defNumberVector', 'defSwitchVector','defTextVector']:
                        if el.get('device') == device and el.get('name') in VECTORS:
                            vectors[el.get('name')] = dict(permission=el.get('perm'),state=el.get('state'),
                                elements=[dict(name=c.get('name'), label=c.get('label', c.get('name', '')),
                                               value=(c.text or '').strip(), min=c.get('min'), max=c.get('max'),
                                               step=c.get('step')) for c in el])
                        el.clear()
    except (OSError, ET.ParseError):
        raise CameraError('local-indi-unavailable', 503) from None
    return capabilities(vectors)


def capabilities(vectors):
    try:
        v = vectors['CCD_EXPOSURE']
        if v['permission'] not in ['rw', 'wo']:
            raise ValueError()
        exp = next(e for e in v['elements'] if e['name'] == 'CCD_EXPOSURE_VALUE')
        lo, hi = finite(exp['min'], 0, 86400), finite(exp['max'], 0, 86400)
        if hi <= 0 or hi < lo:
            raise ValueError()
        def options(name):
            return [dict(id=e['name'], label=e['label'][:96], selected=e['value'] == 'On')
                    for e in vectors.get(name, {}).get('elements', [])[:128]
                    if isinstance(e['name'], str) and re.fullmatch(r'[\w.-]{1,96}', e['name'])]
        frames = options('CCD_FRAME_TYPE')
        live=options('CCD_VIDEO_STREAM')
        controls={}
        subsecond=[];presets=[]
        for entry in vectors.get('CCD_EXPOSURE_PRESETS',{}).get('elements',[])[:256]:
            label=str(entry.get('label',''))[:40]
            if not re.fullmatch(r'\d+(?:\.\d+)?(?:/\d+)?',label):continue
            try:
                seconds=float(Fraction(label))
                if lo<=seconds<=min(hi,3600):presets.append(dict(label=label,seconds=seconds))
                if 0<seconds<1:subsecond.append(dict(label=label,seconds=seconds))
            except (ValueError,ZeroDivisionError,OverflowError):continue
        force=vectors.get('CCD_FORCE_BLOB',{})
        force_bulb=(force.get('permission')=='rw' and {'On','Off'}<={e.get('name') for e in force.get('elements',[])})
        preview_limit=None
        vector=vectors.get('LIMITS',{})
        element=next((e for e in vector.get('elements',[]) if e.get('name')=='LIMITS_PREVIEW_FPS'),None)
        if element and vector.get('permission')=='rw':
            try:
                floor=finite(element.get('min'),1,120);ceiling=finite(element.get('max'),floor,1e6)
                preview_limit=dict(value=finite(element.get('value'),floor,min(120,ceiling)),min=floor,max=min(120,ceiling))
            except (ValueError,TypeError):pass
        for key,candidates in {'gain':[('CCD_GAIN','GAIN'),('CCD_CONTROLS','Gain')],
                               'offset':[('CCD_OFFSET','OFFSET'),('CCD_CONTROLS','Offset')]}.items():
            for prop,element in candidates:
                vector=vectors.get(prop,{})
                item=next((e for e in vector.get('elements',[]) if e['name']==element),None)
                if vector.get('permission')=='rw' and item:
                    try:
                        control_lo=finite(item['min'],-1e6,1e9);control_hi=finite(item['max'],control_lo,1e9)
                        controls[key]=dict(property=prop,element=element,min=control_lo,max=control_hi,
                                           step=finite(item.get('step') or 0,0,1e9),value=finite(item['value'],control_lo,control_hi))
                    except (ValueError,TypeError):continue
                    break
        return dict(liveView=(vectors.get('CCD_VIDEO_STREAM',{}).get('permission')=='rw' and
                             {'STREAM_ON','STREAM_OFF'} <= {e['id'] for e in live}),
                    controls=controls,
                    previewFpsLimit=preview_limit,
                    liveEncoder=(next((e['id'] for e in options('CCD_STREAM_ENCODER') if e['selected']),None) if vectors.get('CCD_STREAM_ENCODER',{}).get('permission')=='rw' and {'RAW','MJPEG'}<={e['id'] for e in options('CCD_STREAM_ENCODER')} else None),
                    liveZoom=([1,5,10] if vectors.get('eoszoom',{}).get('permission')=='rw' and any(e.get('name')=='eoszoom' for e in vectors.get('eoszoom',{}).get('elements',[])) else []),
                    exposureBusy=v.get('state')=='Busy',
                    forceBulb=(next((e.get('value')=='On' for e in force.get('elements',[]) if e.get('name')=='On'),False) if force_bulb else None),
                    subsecondPresets=subsecond,
                    exposurePresets=presets,
                    captureTargetRam=(next((e.get('value')=='On' for e in vectors['CCD_CAPTURE_TARGET']['elements'] if e['name']=='RAM'),False) if 'CCD_CAPTURE_TARGET' in vectors else None),
                    exposure=dict(min=max(lo, .000001), max=min(hi, 3600)),
                    frameTypes=[k for k in FRAME_TYPES if any(e['id'] == 'FRAME_' + k for e in frames)],
                    iso=options('CCD_ISO'), formats=options('CCD_CAPTURE_FORMAT'),
                    encodings=[dict(id=('FITS' if e['id'] == 'FORMAT_FITS' else 'Native'), label=e['label'])
                               for e in options('CCD_TRANSFER_FORMAT') if e['id'] in ['FORMAT_FITS', 'FORMAT_NATIVE']])
    except (KeyError, ValueError, TypeError, StopIteration):
        raise CameraError('camera-capabilities-unavailable', 503) from None


def configuration(data, caps):
    allowed = {'camera', 'exposure', 'quantity', 'frameType', 'target', 'isoIndex', 'formatId', 'encoding', 'separateFolders'}
    if not isinstance(data, dict) or set(data)-{'gain','offset'} != allowed:
        raise CameraError('invalid-settings', 400)
    try:
        exposure = finite(data['exposure'], caps['exposure']['min'], caps['exposure']['max'])
        if exposure<1 and caps.get('forceBulb') is not None and not any(abs(exposure-p['seconds'])<1e-8 for p in caps.get('subsecondPresets',[])):
            raise CameraError('subsecond-preset-required',400)
        qty = data['quantity']
        if type(qty) is not int or not 1 <= qty <= 999 or data['frameType'] not in caps['frameTypes']:
            raise ValueError()
        if data['encoding'] not in [e['id'] for e in caps['encodings']] or type(data['separateFolders']) is not bool:
            raise ValueError()
        iso = data['isoIndex']
        if iso is not None and (type(iso) is not int or not 0 <= iso < len(caps['iso'])):
            raise ValueError()
        formats = caps['formats']
        fmt = next((e for e in formats if e['id'] == data['formatId']), None)
        if data['formatId'] is not None and fmt is None:
            raise ValueError()
        if formats and fmt is None:
            fmt = next((e for e in formats if e['selected']), None)
            if fmt is None:
                raise ValueError()
        extra={}
        for key in ['gain','offset']:
            if data.get(key) is not None:
                spec=caps.get('controls',{}).get(key)
                if not spec:raise ValueError()
                extra[key]=dict(spec,value=finite(data[key],spec['min'],spec['max']))
        return dict(data, exposure=exposure, target=slug(data['target']),
                    formatLabel=fmt['label'] if fmt else '',driverControls=extra)
    except (ValueError, TypeError, KeyError):
        raise CameraError('invalid-settings', 400) from None


def sequence_xml(settings, directory, date, session_tag=None):
    """Minimal native ESQ. Intentionally no scripts/filter/rotation/cooling/ADU."""
    root = ET.Element('SequenceQueue', version='2.6')
    for tag in ['GuideDeviation', 'GuideStartDeviation', 'RefocusOnTemperatureDelta', 'RefocusEveryN', 'RefocusOnMeridianFlip']:
        ET.SubElement(root, tag, enabled='false').text = '0'
    ET.SubElement(root, 'HFRCheck', enabled='false')
    job = ET.SubElement(root, 'Job')
    prefix = f"{settings['frameType'].lower()}-{settings['target']}-{date}"
    if session_tag:
        if not re.fullmatch(r'\d{6}-[a-f0-9]{6}',session_tag):raise CameraError('invalid-settings',400)
        prefix+='-'+session_tag
    fields = {'Exposure': str(settings['exposure']), 'Encoding': settings['encoding'],
              'Type': FRAME_TYPES[settings['frameType']], 'Count': str(settings['quantity']),
              'Delay': '0', 'TargetName': settings['target'], 'GuideDitherPerJob': '-1',
              'FITSDirectory': str(directory), 'PlaceholderFormat': '/' + prefix + '-%s4',
              'PlaceholderSuffix': '1', 'UploadMode': '0'}
    if settings['formatLabel']:
        fields['Format'] = settings['formatLabel']
    if settings['isoIndex'] is not None:
        fields['ISOIndex'] = str(settings['isoIndex'])
    for key, value in fields.items():
        ET.SubElement(job, key).text = value
    if settings.get('driverControls'):
        properties=ET.SubElement(job,'Properties');vectors={}
        for spec in settings['driverControls'].values():
            if spec['property'] not in vectors:vectors[spec['property']]=ET.SubElement(properties,'PropertyVector',name=spec['property'])
            ET.SubElement(vectors[spec['property']],'OneElement',name=spec['element']).text=str(spec['value'])
    calibration = ET.SubElement(job, 'Calibration')
    ET.SubElement(ET.SubElement(calibration, 'PreAction'), 'Type').text = '0'
    ET.SubElement(ET.SubElement(calibration, 'FlatDuration', dark='false'), 'Type').text = 'Manual'
    return ET.tostring(root, encoding='utf-8', xml_declaration=True), prefix


class CameraController:
    def __init__(self, root=None, bus=None, definitions=read_definitions, clock=None):
        self.root = Path(root or Path.home() / 'Astroberry-Capturas')
        self.bus = bus or Bus()
        self.definitions = definitions
        self.clock = clock or (lambda: datetime.now().astimezone())
        self.lock = threading.Lock()
        self.csrf = secrets.token_urlsafe(32)
        self.arm = None
        self.operation_guard=None
        self.equipment_guard=None
        self.mount_allowed=lambda name,owner:False
        self.run = None
        self.results = {}
        self.pending = None
        self.live = None
        self.live_owner = None
        self.live_error = None
        self.live_zoom_changed = False
        self.live_preview_restore = None
        self.live_encoder_restore = None
        self.force_bulb_restore = None
        self.journal=SessionJournal(self.root)

    def storage_status(self):
        reserve=256*1024*1024
        try:
            probe=self.root
            while not probe.exists() and probe.parent!=probe:probe=probe.parent
            free=shutil.disk_usage(probe).free
            return dict(freeBytes=free,reserveBytes=reserve,canStart=free>=reserve,error=None)
        except OSError:return dict(freeBytes=None,reserveBytes=reserve,canStart=False,error='storage-unavailable')

    def persist_session(self,stage,run=None):
        try:self.journal.save(run or self.run,stage,self.force_bulb_restore is not None,self.bus.session_identity() if hasattr(self.bus,'session_identity') else None)
        except (OSError,ValueError):
            self.journal.error=True
            raise CameraError('session-recording-failed',503) from None

    def recovery_snapshot(self,current=None):
        record=self.journal.record
        if not record:return dict(error='session-record-invalid') if self.journal.error else None
        run=record['run'];settings=run['settings'];eligible=False
        same_boot=bool(self.journal.boot and record['boot']==self.journal.boot)
        if not self.run and record['stage']=='started' and same_boot and self.bus.owner==run['owner'] and current==run['camera']:
            try:eligible=bool(record.get('busId') and hasattr(self.bus,'session_identity') and self.bus.session_identity()==record['busId'] and self.bus.capture('getJobCount')=='1')
            except CameraError:pass
        return dict(id=run['id'],directory=run['relative'],date=run['date'],camera=run['camera'],exposure=settings['exposure'],quantity=settings['quantity'],frameType=settings['frameType'],sameBoot=same_boot,stage=record['stage'],canRecover=eligible,error='session-record-invalid' if self.journal.error else None)

    def restore_force_bulb(self):
        if not self.force_bulb_restore:return
        owner,camera=self.force_bulb_restore
        self.bus.bind()
        if self.bus.owner!=owner:raise CameraError('capture-ownership-lost')
        caps=self.definitions(camera)
        if caps.get('exposureBusy'):raise CameraError('camera-exposure-active')
        if self.queue_state() not in ['Invalid','Idle','Complete','Aborted','Error']:raise CameraError('capture-active')
        if caps.get('liveView') and self.bus.indi('getSwitch',camera,'CCD_VIDEO_STREAM','STREAM_ON')=='On':raise CameraError('live-view-active')
        if caps.get('forceBulb') is not True:
            self.bus.enable_force_bulb(camera)
            self.confirm_force_bulb(camera,True)
        # This gphoto driver can retain a preset shutter state after Force BULB
        # is restored. A camera-only reconnect resets it before another job.
        self.bus.reconnect_camera(camera)
        # The driver creates a fresh gphoto context on connect. Reapply the
        # preference even when the property still displays its old value.
        self.bus.enable_force_bulb(camera)
        self.confirm_force_bulb(camera,True)
        self.force_bulb_restore=None

    def confirm_force_bulb(self,camera,expected):
        deadline=time.monotonic()+2
        while True:
            if self.definitions(camera).get('forceBulb') is expected:return
            if time.monotonic()>=deadline:raise CameraError('camera-setting-unconfirmed')
            time.sleep(.05)

    def stop_live(self):
        if not self.live:return dict(ok=True)
        receiver=self.live
        try:
            self.bus.bind()
            if self.live_owner != (self.bus.owner,self.bus.capture('camera')):
                raise CameraError('live-camera-changed')
            # Zoom reset failure must never prevent stopping our stream.
            reset_error=None
            if self.live_zoom_changed:
                try:self.set_live_zoom(self.live_owner[1],1)
                except CameraError as error:reset_error=error
            self.bus.capture('toggleVideo','false')
            try:self.restore_preview_fps()
            finally:self.restore_live_encoder()
            if reset_error:raise reset_error
        finally:
            receiver.close()
            self.live=None
            self.live_owner=None
            self.live_zoom_changed=False
        return dict(ok=True)

    def confirm_preview_fps(self,camera,value):
        self.bus.preview_fps(camera,value)
        deadline=time.monotonic()+2
        while True:
            observed=self.bus.preview_fps(camera)
            if observed['state']=='Ok' and abs(observed['value']-value)<1e-6:return
            if observed['state']=='Alert' or time.monotonic()>=deadline:raise CameraError('camera-setting-unconfirmed')
            time.sleep(.05)

    def confirm_live_encoder(self,camera,value):
        self.bus.live_encoder(camera,value)
        deadline=time.monotonic()+2
        while True:
            observed=self.bus.live_encoder(camera)
            if observed['state']=='Ok' and observed['value']==value:return
            if observed['state']=='Alert' or time.monotonic()>=deadline:raise CameraError('camera-setting-unconfirmed')
            time.sleep(.05)

    def restore_live_encoder(self):
        if not self.live_encoder_restore:return
        owner,camera,original=self.live_encoder_restore
        self.bus.bind()
        if owner!=self.bus.owner:raise CameraError('live-camera-changed')
        if self.bus.indi('getSwitch',camera,'CCD_VIDEO_STREAM','STREAM_ON')!='Off':raise CameraError('live-view-active')
        if self.bus.live_encoder(camera)['value']=='MJPEG':self.confirm_live_encoder(camera,original)
        self.live_encoder_restore=None

    def restore_preview_fps(self):
        if not self.live_preview_restore:return
        owner,camera,original,applied=self.live_preview_restore
        self.bus.bind()
        if owner!=self.bus.owner:raise CameraError('live-camera-changed')
        if self.bus.indi('getSwitch',camera,'CCD_VIDEO_STREAM','STREAM_ON')!='Off':raise CameraError('live-view-active')
        # Preserve a setting changed by another controller since our write.
        if abs(self.bus.preview_fps(camera)['value']-applied)<1e-6:self.confirm_preview_fps(camera,original)
        self.live_preview_restore=None

    def set_live_zoom(self,camera,value):
        self.bus.live_zoom(camera,value)
        deadline=time.monotonic()+5
        while True:
            observed=self.bus.live_zoom(camera)
            if observed['state']=='Ok' and observed['value']==str(value):return
            if observed['state']=='Alert' or time.monotonic()>=deadline:raise CameraError('live-zoom-unconfirmed')
            time.sleep(.1)

    def watch_live(self,receiver):
        while receiver.active and time.monotonic()-receiver.accessed<15:
            time.sleep(1)
        with self.lock:
            if self.live is receiver:
                self.live_error=receiver.error or 'live-expired'
                try:self.stop_live()
                except CameraError:self.live_error='live-camera-changed'

    def live_snapshot(self,camera,caps):
        observed=self.bus.indi('getSwitch',camera,'CCD_VIDEO_STREAM','STREAM_ON') if caps['liveView'] else 'Off'
        zoom=self.bus.live_zoom(camera) if caps.get('liveZoom') and self.live else None
        return dict(supported=caps['liveView'],active=True if observed=='On' else False if observed=='Off' else None,
                    zoom=(int(zoom['value']) if zoom and zoom['state']=='Ok' and zoom['value'] in ['1','5','10'] else None),
                    owned=self.live is not None and self.live_owner==(self.bus.owner,camera),
                    sequence=self.live.sequence if self.live else 0,error=self.live_error)

    def queue_state(self):
        # Queue summary alone never reports Paused in KStars 3.8.
        status = self.bus.prop('/KStars/Ekos/Capture', CAPTURE, 'status')
        state = self.bus.capture('getSequenceQueueStatus')
        if status == '4':
            return 'Paused'
        if status == '3':
            return 'PausePending'
        if state not in ['Invalid', 'Idle', 'Complete', 'Aborted', 'Error', 'Running', 'Waiting', 'Suspended']:
            raise CameraError('capture-data-invalid', 502)
        return state

    def ready(self, selected=None):
        self.bus.bind()
        # Aggregate INDI may remain Pending while unrelated shared devices are
        # disconnected. Every selected camera/train is still verified below.
        if self.bus.prop('/KStars/Ekos', 'org.kde.kstars.Ekos', 'ekosStatus') != '2' or self.bus.prop('/KStars/Ekos', 'org.kde.kstars.Ekos', 'indiStatus') not in ['1','2','3']:
            raise CameraError('ekos-not-ready')
        self.bus.contract()
        names = self.bus.indi('getDevices').splitlines()
        if len(names) > 64 or any(len(n) > 96 or any(ord(c) < 32 for c in n) for n in names):
            raise CameraError('inventory-unavailable', 503)
        cameras = []
        for name in names:
            props = self.bus.indi('getProperties', name).splitlines()
            connected = self.bus.indi('getSwitch', name, 'CONNECTION', 'CONNECT') == 'On'
            executable=require_real_device(self.bus,name,props) if connected else ''
            camera = name + '.CCD_EXPOSURE.CCD_EXPOSURE_VALUE' in props
            approved_mount=(connected and name+'.EQUATORIAL_EOD_COORD.RA' in props and self.mount_allowed(name,self.bus.owner))
            passive_aux=executable in ['indi_gpsd','indi_skysafari']
            if connected and not camera and not approved_mount and not passive_aux:
                raise CameraError('camera-only-required')
            if connected and camera:
                cameras.append(name)
        if not cameras:raise CameraError('select-ekos-camera')
        self.bus._connected_cameras=cameras
        current = self.bus.capture('camera')
        if current not in cameras or selected is not None and current != selected:
            raise CameraError('select-ekos-camera')
        # Capture can otherwise start other subsystems via an existing train.
        try:
            if self.bus.prop('/KStars/Ekos/Scheduler', 'org.kde.kstars.Ekos.Scheduler', 'status') != '0':
                raise CameraError('scheduler-active')
        except CameraError:
            raise CameraError('scheduler-not-idle') from None
        return cameras, current

    def owned(self):
        r = self.run
        if not r or self.bus.owner != r['owner'] or self.bus.capture('camera') != r['camera']:
            raise CameraError('capture-ownership-lost')
        if self.bus.capture('getJobCount') != '1':
            raise CameraError('capture-ownership-lost')
        s = r['settings']
        if (self.bus.capture('getJobImageCount', 0) != str(s['quantity']) or
            self.bus.capture('getJobFrameType', 0) != str(FRAME_ENUM[s['frameType']]) or
            abs(float(self.bus.capture('getJobExposureDuration', 0)) - s['exposure']) > 1e-7 or
            self.bus.capture('getJobPlaceholderFormat') != r['placeholder']):
            raise CameraError('capture-ownership-lost')

    def completed_image(self,path):
        r=self.run
        if not r or not isinstance(path,str) or '/' not in path:return False
        folder,name=path.rsplit('/',1)
        match=re.fullmatch(re.escape(r['prefix'])+r'-(\d+)(?:_(\d+))?\.(?:fits?|fts|cr2|cr3|nef|arw|dng|raf|orf|rw2|pef|raw|jpe?g|png|tiff?)',name,re.I)
        settings=r.get('settings',{});extension=Path(name).suffix.lower()
        if settings.get('encoding')=='FITS' and extension not in ['.fit','.fits','.fts']:return False
        if settings.get('encoding')=='Native' and settings.get('formatLabel','').upper()=='RAW' and extension not in ['.cr2','.cr3','.nef','.arw','.dng','.raf','.orf','.rw2','.pef','.raw']:return False
        return bool(folder==r['relative'] and match and 0<int(match[2] or match[1])<=r.get('observed_completed',0))

    def saved_images(self):
        if not self.run or not self.run.get('observed_completed'):return []
        from capture_files import CaptureFiles,FileError
        try:entries=CaptureFiles(self.root).listing(self.run['relative'])['entries']
        except FileError:return []
        return [e for e in entries if e['kind']=='file' and e['size']>0 and self.completed_image(e['path'])]

    def latest_image(self,images=None):
        if images is None:images=self.saved_images()
        def index(entry):
            match=re.search(r'-(\d+)(?:_(\d+))?\.[^.]+$',entry['name'])
            return int(match[2] or match[1])
        return max(images,key=index)['path'] if images else None

    def snapshot(self):
        with self.lock:
            data = dict(schemaVersion=1, source='ekos-camera', simulated=False, csrf=self.csrf,
                        ready=False, armed=False, cameras=[], camera=None, capabilities=None,
                        run=None, error=None,warning=None,capabilitiesPending=False,queueState=None, observedAt=int(time.time() * 1000))
            data['live']=dict(supported=False,active=None,owned=False,sequence=0,error=self.live_error)
            try:
                cameras, current = self.ready()
                data.update(ready=True, cameras=cameras, camera=current)
                try:data['capabilities'] = self.definitions(current)
                except CameraError as error:
                    if error.code not in ['camera-capabilities-unavailable','local-indi-unavailable']:raise
                    # Option discovery can be transient during transfer. Keep
                    # independently verified native progress, never stale options.
                    data['warning']=error.code;data['capabilitiesPending']=True
                if data['capabilities'] is not None:data['live']=self.live_snapshot(current,data['capabilities'])
                elif self.live:data['live']=self.live_snapshot(current,dict(liveView=True))
                data['queueState']=self.queue_state()
                if self.arm and (self.arm['owner'] != self.bus.owner or self.arm['camera'] != current):
                    self.arm = None
                data['armed'] = self.arm is not None
                if self.run:
                    self.owned()
                    state = self.queue_state()
                    self.run['finished'] = (state in ['Complete', 'Aborted', 'Error', 'Idle'] and not self.pending
                                            and data['capabilities'] is not None and not data['capabilities'].get('exposureBusy'))
                    if self.pending:
                        action, since = self.pending
                        acknowledged = (state in ['Running', 'Complete', 'Error', 'Aborted'] if action in ['start', 'resume']
                                        else state in ['PausePending', 'Paused', 'Complete', 'Error', 'Aborted'] if action == 'pause'
                                        else state in ['Aborted', 'Idle', 'Complete', 'Error'])
                        if acknowledged:
                            self.pending = None
                        elif time.monotonic() - since > 25:
                            raise CameraError('command-response-uncertain')
                    completed = int(self.bus.capture('getJobImageProgress', 0))
                    total = self.run['settings']['quantity']
                    if not 0 <= completed <= total:
                        raise CameraError('capture-data-invalid', 502)
                    self.run['observed_completed']=completed
                    try:
                        remaining = finite(self.bus.capture('getJobExposureProgress', 0), 0, self.run['settings']['exposure'])
                    except ValueError:
                        remaining = None
                    data['run'] = dict(id=self.run['id'], state=state, completed=completed, total=total,
                        exposure=self.run['settings']['exposure'], remaining=remaining,
                        frameType=self.run['settings']['frameType'], prefix=self.run['prefix'],
                        directory=self.run['relative'], date=self.run['date'])
                    images=self.saved_images()
                    indices={int((match[2] or match[1])) for image in images
                             if (match:=re.search(r'-(\d+)(?:_(\d+))?\.[^.]+$',image['name']))}
                    data['run'].update(saved=len(indices),savedFileCount=len(images),savedBytes=sum(image['size'] for image in images),latestImage=self.latest_image(images))
                    data['pendingCommand'] = self.pending[0] if self.pending else None
            except CameraError as e:
                data['error'] = e.code
                data['ready'] = False
                data['armed'] = False
            except (ValueError, TypeError, ET.ParseError):
                data['error'] = 'capture-data-invalid'
                data['ready'] = False
                data['armed'] = False
            data['storage']=self.storage_status()
            data['recovery']=self.recovery_snapshot(data.get('camera') if data['ready'] else None)
            return data

    def command(self, action, body):
        if action not in ['arm', 'release', 'recover', 'start', 'pause', 'resume', 'abort','live-start','live-stop','live-zoom','clear']:
            raise CameraError('action-denied', 404)
        if not isinstance(body, dict) or not re.fullmatch(r'[a-zA-Z0-9-]{16,80}', str(body.get('requestId', ''))):
            raise CameraError('invalid-request', 400)
        key = body['requestId']
        fingerprint = hashlib.sha256(json.dumps([action, body], sort_keys=True).encode()).hexdigest()
        with self.lock:
            if key in self.results:
                old, result = self.results[key]
                if old != fingerprint:
                    raise CameraError('request-id-reused', 409)
                if 'error' in result:
                    raise CameraError(result['error'], result['status'])
                return result
            # Reserve before any physical call: never retry an ambiguous exposure.
            self.results[key] = fingerprint, dict(error='command-response-uncertain', status=409)
            if len(self.results) > 128:
                del self.results[next(iter(self.results))]
            try:
                result = self._command(action, body)
            except CameraError as e:
                self.results[key] = fingerprint, dict(error=e.code, status=e.status)
                raise
            self.results[key] = fingerprint, result
            return result

    def _command(self, action, body):
        if self.operation_guard and action not in ['abort','live-stop']:self.operation_guard(action)
        if self.pending and action not in ['abort','live-stop']:
            raise CameraError('command-pending')
        if action=='live-stop':return self.stop_live()
        if action=='clear':
            if not self.run:raise CameraError('capture-not-owned')
            self.owned()
            if self.live or self.pending or self.queue_state() not in ['Idle','Complete','Aborted','Error']:raise CameraError('capture-active')
            if self.definitions(self.run['camera']).get('exposureBusy'):raise CameraError('camera-exposure-active')
            self.restore_force_bulb()
            self.bus.capture('clearSequenceQueue')
            if self.bus.capture('getJobCount')!='0':raise CameraError('capture-state-changed')
            previous=self.run;self.run=None;self.arm=None
            self.persist_session('cleared',previous)
            return dict(ok=True)
        if action == 'release':
            if self.live:raise CameraError('live-view-active')
            if self.run and self.queue_state() not in ['Idle', 'Complete', 'Aborted', 'Error']:
                raise CameraError('capture-active')
            self.restore_force_bulb()
            self.arm = None
            if self.run:self.persist_session('started')
            return dict(ok=True)
        camera = body.get('camera')
        if not isinstance(camera, str):
            raise CameraError('invalid-camera', 400)
        _, current = self.ready(camera)
        if action in ['start','live-start'] and self.equipment_guard:self.equipment_guard()
        if action=='recover':
            record=self.journal.record
            if self.run or self.live or self.arm:raise CameraError('capture-active')
            if not record or record['stage']!='started' or not self.journal.boot or record['boot']!=self.journal.boot or body.get('sessionId')!=record['run']['id']:raise CameraError('recovery-unavailable')
            if not record.get('busId') or not hasattr(self.bus,'session_identity') or self.bus.session_identity()!=record['busId']:raise CameraError('recovery-unavailable')
            run=json.loads(json.dumps(record['run']))
            if run['owner']!=self.bus.owner or run['camera']!=current:raise CameraError('recovery-unavailable')
            if not self.bus.verify_recovery_train(current,run['train']):raise CameraError('capture-train-unavailable')
            self.definitions(current)
            self.run=run
            try:self.owned()
            except (CameraError,ValueError,TypeError):self.run=None;raise CameraError('recovery-queue-mismatch') from None
            self.force_bulb_restore=(run['owner'],current) if record['restoreBulb'] else None
            public={k:run['settings'].get(k) for k in ['exposure','quantity','frameType','target','isoIndex','formatId','encoding','separateFolders','gain','offset']}
            return dict(ok=True,recovered=True,settings=public)
        if action == 'arm':
            if self.queue_state() not in ['Invalid', 'Idle', 'Complete', 'Aborted', 'Error']:
                if not self.run:raise CameraError('capture-active')
                self.owned()
            if self.bus.capture('getJobCount') != '0':
                if not self.run:
                    raise CameraError('existing-ekos-queue')
                self.owned()
            self.definitions(current)
            self.arm = dict(owner=self.bus.owner, camera=current)
            return dict(ok=True)
        if not self.arm or self.arm != dict(owner=self.bus.owner, camera=current):
            raise CameraError('camera-not-armed')
        if action=='live-zoom':
            value=body.get('zoom')
            if type(value) is not int or value not in [1,5,10]:raise CameraError('invalid-live-zoom',400)
            if not self.live or self.live_owner!=(self.bus.owner,current):raise CameraError('live-not-owned')
            if not self.definitions(current).get('liveZoom'):raise CameraError('live-zoom-unsupported')
            if self.queue_state() not in ['Invalid','Idle','Complete','Aborted','Error']:raise CameraError('capture-active')
            self.live_zoom_changed=True
            self.set_live_zoom(current,value)
            return dict(ok=True)
        if action=='live-start':
            if self.queue_state() not in ['Invalid','Idle','Complete','Aborted','Error']:
                raise CameraError('capture-active')
            if self.run:self.owned()
            elif self.bus.capture('getJobCount')!='0':raise CameraError('existing-ekos-queue')
            caps=self.definitions(current)
            if caps.get('exposureBusy'):raise CameraError('camera-exposure-active')
            if not caps['liveView']:raise CameraError('live-unsupported')
            if self.live or self.bus.indi('getSwitch',current,'CCD_VIDEO_STREAM','STREAM_ON')!='Off':
                raise CameraError('live-view-active')
            self.restore_preview_fps()
            self.restore_live_encoder()
            self.bus.contract(live=True)
            try:from PIL import Image
            except ImportError:raise CameraError('live-decoder-unavailable',503) from None
            receiver=LiveReceiver(current)
            try:receiver.start()
            except ConnectionError:raise CameraError('live-stream-unavailable',503) from None
            self.live=receiver;self.live_owner=(self.bus.owner,current);self.live_error=None
            try:
                limit=caps.get('previewFpsLimit')
                if limit:
                    target=min(60,limit['max'])
                    if target>limit['value']:
                        self.live_preview_restore=(self.bus.owner,current,limit['value'],target)
                        self.confirm_preview_fps(current,target)
                if caps.get('liveEncoder')=='RAW':
                    self.live_encoder_restore=(self.bus.owner,current,'RAW')
                    self.confirm_live_encoder(current,'MJPEG')
                    # Let the acknowledged encoder change settle before frames.
                    time.sleep(.3)
                self.bus.capture('toggleVideo','true')
            except CameraError:
                try:self.stop_live()
                except CameraError:pass
                raise
            threading.Thread(target=self.watch_live,args=(receiver,),daemon=True).start()
            return dict(ok=True,accepted=True)
        if action != 'start':
            self.owned()
            status = self.queue_state()
            if action == 'pause' and status == 'Running':
                self.pending = action, time.monotonic()
                self.bus.capture('pause')
            elif action == 'resume' and status == 'Paused':
                storage=self.storage_status()
                if not storage['canStart']:raise CameraError(storage['error'] or 'capture-storage-low',507)
                self.pending = action, time.monotonic()
                # start() starts a pending job; it does NOT resume its paused continuation.
                self.bus.capture('toggleSequence')
            elif action == 'abort' and (self.pending or status in ['Running', 'Paused', 'PausePending', 'Waiting', 'Suspended']):
                train = self.run.get('train')
                if not train:
                    # abort("") would abort ALL camera trains in KStars.
                    raise CameraError('capture-train-unavailable')
                self.pending = action, time.monotonic()
                self.bus.capture('abort', train)
            else:
                raise CameraError('capture-state-changed')
            return dict(ok=True, accepted=True)
        if self.queue_state() not in ['Invalid', 'Idle', 'Complete', 'Aborted', 'Error']:
            raise CameraError('capture-active')
        if self.run:
            self.owned()
        elif self.bus.capture('getJobCount') != '0':
            raise CameraError('existing-ekos-queue')
        caps = self.definitions(current)
        if caps.get('exposureBusy'):raise CameraError('camera-exposure-active')
        if caps.get('captureTargetRam') is False:raise CameraError('camera-ram-required')
        if self.live or caps['liveView'] and self.bus.indi('getSwitch',current,'CCD_VIDEO_STREAM','STREAM_ON')!='Off':
            raise CameraError('live-view-active')
        settings = configuration(body.get('settings'), caps)
        if settings['camera'] != current:
            raise CameraError('invalid-camera', 400)
        storage=self.storage_status()
        if not storage['canStart']:raise CameraError(storage['error'] or 'capture-storage-low',507)
        use_preset=(settings['exposure']<1 or any(abs(settings['exposure']-entry['seconds'])<1e-8 for entry in caps.get('exposurePresets',[])))
        if not use_preset and self.force_bulb_restore:
            self.restore_force_bulb()
        if use_preset and caps.get('forceBulb') is True:
            self.force_bulb_restore=(self.bus.owner,current)
            self.bus.disable_force_bulb(current)
            self.confirm_force_bulb(current,False)
        now = self.clock()
        date = now.strftime('%d%m%Y')
        run_id = now.strftime('%Y%m%d-%H%M%S') + '-' + secrets.token_hex(3)
        # Each run gets an exclusive directory; never overwrite old files.
        directory = self.root / (settings['target'] + '_' + date)
        if settings['separateFolders']:
            directory /= settings['frameType'].lower()
        directory /= run_id
        directory.mkdir(parents=True, exist_ok=False)
        xml, prefix = sequence_xml(settings, directory, date,run_id[9:])
        queue = directory / 'sequence.esq'
        queue.write_bytes(xml)
        (directory / 'session.json').write_text(json.dumps(dict(settings=settings, date=date,
            dateSource='Pi local timezone at sequence start', id=run_id), ensure_ascii=True, indent=2))
        candidate=dict(owner=self.bus.owner,camera=current,id=run_id,settings=settings,
                       placeholder='/'+prefix+'-%s4',prefix=prefix,date=date,relative=directory.relative_to(self.root).as_posix())
        self.persist_session('prepared',candidate)
        if self.bus.capture('loadSequenceQueue', str(queue), '', 'true', settings['target']) != 'true':
            raise CameraError('queue-load-failed', 502)
        self.run = dict(owner=self.bus.owner, camera=current, id=run_id, settings=settings,
                        placeholder='/' + prefix + '-%s4', prefix=prefix, date=date,
                        relative=directory.relative_to(self.root).as_posix())
        self.owned()
        # Check again after loading: settings can change outside the PWA.
        self.ready(current)
        self.pending = 'start', time.monotonic()
        train = self.bus.capture('start', '')
        if not train or len(train) > 96 or any(ord(c) < 32 for c in train):
            raise CameraError('capture-train-unavailable')
        self.run['train'] = train
        self.persist_session('started')
        return dict(ok=True, accepted=True, id=run_id)
