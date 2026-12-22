"""Ordered persistent INDI transport. Reads/caches only; writes are explicit."""
import copy,socket,threading,time,xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
from camera_control import CameraError


class MountChannel:
    def __init__(self,address=('127.0.0.1',7624)):
        self.address=address;self.condition=threading.Condition();self.write_lock=threading.RLock()
        self.vectors={};self.revisions={};self.sequence=0;self.sock=None;self.connected_at=0
        self.last_received=0;self.thread=None;self.closed=threading.Event()

    def start(self):
        with self.condition:
            if self.thread is None:
                self.thread=threading.Thread(target=self.reader,daemon=True,name='onstep-indi-channel');self.thread.start()

    def reader(self):
        while not self.closed.is_set():
            connection=None
            try:
                connection=socket.create_connection(self.address,timeout=1);connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);connection.settimeout(.2)
                parser=ET.XMLPullParser(events=['start','end']);parser.feed('<root>');root=None
                with self.write_lock:
                    with self.condition:
                        self.sock=connection;self.vectors={};self.revisions={};self.connected_at=time.monotonic();self.last_received=0
                    connection.sendall(b'<getProperties version="1.7"/>\n')
                heartbeat=time.monotonic()+1
                while not self.closed.is_set():
                    if time.monotonic()>=heartbeat:
                        with self.condition:
                            names=[n for (n,p),v in self.vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
                        query='<getProperties version="1.7"'+(' device='+quoteattr(names[0])+' name="CONNECTION"' if len(names)==1 else '')+'/>'
                        with self.write_lock:connection.sendall(query.encode()+b'\n')
                        heartbeat=time.monotonic()+1
                    try:chunk=connection.recv(65536)
                    except socket.timeout:
                        if time.monotonic()-max(self.last_received,self.connected_at)>4:raise OSError('stale INDI')
                        continue
                    if not chunk:raise OSError('INDI closed')
                    parser.feed(chunk)
                    for event,element in parser.read_events():
                        if root is None and event=='start':root=element
                        if event!='end':continue
                        if element.tag.endswith('Vector'):
                            key=(element.get('device'),element.get('name'))
                            with self.condition:
                                previous=self.vectors.get(key,dict(values={},labels={},state=None))
                                previous['state']=element.get('state',previous['state'])
                                previous['values'].update({x.get('name'):(x.text or '').strip() for x in element})
                                previous['labels'].update({x.get('name'):x.get('label') for x in element if x.get('label')})
                                if element.tag.startswith('def'):
                                    previous['limits']={x.get('name'):{k:x.get(k) for k in ['min','max','step']} for x in element if x.tag=='defNumber'}
                                self.sequence+=1;self.revisions[key]=self.sequence;self.vectors[key]=previous
                                self.last_received=time.monotonic();self.condition.notify_all()
                            root.remove(element);element.clear()
                        elif element.tag=='delProperty':
                            with self.condition:
                                for key in list(self.vectors):
                                    if key[0]==element.get('device') and (not element.get('name') or key[1]==element.get('name')):
                                        self.vectors.pop(key,None);self.revisions.pop(key,None)
                                self.condition.notify_all()
                            root.remove(element);element.clear()
                        elif element.tag in ['message','setBLOBVector']:
                            root.remove(element);element.clear()
            except (OSError,ValueError,ET.ParseError):pass
            finally:
                with self.write_lock:
                    with self.condition:
                        self.sock=None;self.vectors={};self.revisions={};self.last_received=0;self.condition.notify_all()
                    if connection:connection.close()
            self.closed.wait(.3)

    def send(self,xml,cancel=None):
        self.start()
        with self.write_lock:
            if cancel is not None and cancel.is_set():raise CameraError('cancelled')
            if self.sock is None:raise CameraError('mount-channel-disconnected')
            try:self.sock.sendall(xml.encode()+b'\n')
            except OSError:raise CameraError('mount-channel-disconnected') from None

    def inventory(self,device=None,wait_seconds=3,ready=None,fresh=False):
        self.start();deadline=time.monotonic()+wait_seconds
        with self.condition:
            # First read can race reader() after bridge startup. Only a query
            # may wait for this initial socket. Never queue or retry a command.
            if fresh and not self.connected_at and self.sock is None:
                self.condition.wait_for(lambda:self.sock is not None or self.closed.is_set(),
                                        timeout=max(0,deadline-time.monotonic()))
            before=self.sequence
            fresh_keys=[k for k in self.vectors if (device is None or k[0]==device) and k[1] in ['CONNECTION','DEVICE_PORT','TELESCOPE_PARK','EQUATORIAL_EOD_COORD','TELESCOPE_TRACK_STATE','TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE','OnStep Status','ABS_ROTATOR_ANGLE','CCD_EXPOSURE']]
        if fresh:
            self.send('\n'.join('<getProperties version="1.7" device='+quoteattr(n)+' name='+quoteattr(p)+'/>' for n,p in fresh_keys) if fresh_keys else '<getProperties version="1.7"/>')
        with self.condition:
            while True:
                healthy=self.sock is not None and 0<time.monotonic()-self.last_received<3
                # Initial discovery includes the other devices for capture guards.
                discovered=time.monotonic()-self.connected_at>=1.5
                values={k:v for k,v in self.vectors.items() if device is None or k[0]==device}
                refreshed=not fresh or self.sequence>before and all(self.revisions.get(k,0)>before for k in fresh_keys)
                if healthy and discovered and refreshed and (ready is None or ready(values)):
                    return copy.deepcopy(values)
                remaining=deadline-time.monotonic()
                if remaining<=0:raise CameraError('mount-channel-state-unavailable')
                self.condition.wait(min(.1,remaining))

    def close(self):
        self.closed.set()
        with self.write_lock:
            if self.sock:
                try:self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
        if self.thread:self.thread.join(2)
