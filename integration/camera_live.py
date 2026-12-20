"""Bounded INDI CCD1 stream receiver. Never starts an exposure or writes files."""
import base64
import io
import socket
import threading
import time
import xml.etree.ElementTree as ET
import zlib
from collections import deque

MAX_BYTES = 24 * 1024 * 1024
MAX_PIXELS = 8 * 1024 * 1024


def jpeg_frame(raw, format_name, width=None, height=None):
    from PIL import Image
    if len(raw) > MAX_BYTES:
        raise ValueError('stream-frame-too-large')
    if format_name == '.stream.z':
        decoder = zlib.decompressobj()
        raw = decoder.decompress(raw, MAX_BYTES + 1)
        if not decoder.eof or decoder.unconsumed_tail or len(raw) > MAX_BYTES:
            raise ValueError('stream-frame-too-large')
        format_name = '.stream'
    if format_name in ['.stream_jpg', '.jpg', '.jpeg']:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format != 'JPEG' or source.width * source.height > MAX_PIXELS:
                raise ValueError('stream-format-unsupported')
            # Validate the complete JPEG, then forward its original bytes.
            # Re-encoding here loses detail without adding camera information.
            source.load()
        return raw
    elif format_name == '.stream':
        if not width or not height or width * height > MAX_PIXELS:
            raise ValueError('stream-dimensions-unavailable')
        pixels = width * height
        mode = 'L' if len(raw) == pixels else 'RGB' if len(raw) == pixels * 3 else None
        if mode is None:
            raise ValueError('stream-format-unsupported')
        image = Image.frombytes(mode, (width, height), raw)
    else:
        # Never label a regular FITS exposure, stale file, or raw DSLR photo as Live View.
        raise ValueError('stream-format-unsupported')
    output = io.BytesIO()
    image.save(output, 'JPEG', quality=95, subsampling=0)
    return output.getvalue()


class LiveReceiver:
    def __init__(self, device):
        self.device = device
        self.ready = threading.Event()
        self.stop_event = threading.Event()
        self.sock = None
        self.active = False
        self.error = None
        self.latest = None
        self.sequence = 0
        self.accessed = time.monotonic()
        self.thread = None
        self.frame_times = deque(maxlen=120)

    def status(self):
        frame=self.latest
        times=list(self.frame_times)
        return dict(active=self.active,sequence=frame[0] if frame else 0,
                    frameTime=frame[1] if frame else None,
                    frameAgeMs=self.frame_age(frame),
                    fps=round((len(times)-1)/(times[-1]-times[0]),1) if len(times)>1 and times[-1]>times[0] else 0,
                    error=self.error)

    def frame_age(self, frame=None):
        frame=self.latest if frame is None else frame
        return max(0,(time.monotonic()-frame[3])*1000) if frame and len(frame)==4 else None

    def start(self):
        self.active = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        if not self.ready.wait(2) or self.error:
            self.close()
            raise ConnectionError('live-receiver-unavailable')

    def close(self):
        self.stop_event.set()
        self.active = False
        if self.sock:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass

    def frame(self, after=0):
        self.accessed = time.monotonic()
        frame = self.latest
        age=self.frame_age(frame)
        return frame[:3] if self.active and frame and frame[0] > after and age is not None and age<5000 else None

    def run(self):
        values = {}
        parser = ET.XMLPullParser(['start', 'end'])
        parser.feed('<stream>')
        root = next(parser.read_events())[1]
        outstanding, tail = 0, b''
        try:
            with socket.create_connection(('127.0.0.1', 7624), timeout=2) as conn:
                self.sock = conn
                conn.settimeout(.5)
                conn.sendall(ET.tostring(ET.Element('getProperties', version='1.7', device=self.device)))
                request = ET.Element('enableBLOB', device=self.device, name='CCD1')
                request.text = 'Also'
                conn.sendall(ET.tostring(request))
                self.ready.set()
                while not self.stop_event.is_set():
                    try:chunk = conn.recv(65536)
                    except socket.timeout:continue
                    if not chunk:raise ConnectionError()
                    outstanding += len(chunk)
                    probe = tail + chunk
                    if outstanding > MAX_BYTES * 2 or b'<!DOCTYPE' in probe.upper() or b'<!ENTITY' in probe.upper():
                        raise ValueError('stream-frame-too-large')
                    tail = probe[-16:]
                    parser.feed(chunk)
                    for event, el in parser.read_events():
                        if event != 'end' or not el.tag.endswith('Vector'):
                            continue
                        if el.get('device') == self.device:
                            name = el.get('name')
                            if name in ['CCD_STREAM_FRAME', 'CCD_FRAME', 'CCD_BINNING']:
                                for child in el:
                                    try:values[(name, child.get('name'))] = int(float(child.text))
                                    except (ValueError, TypeError, OverflowError):pass
                            if el.tag == 'setBLOBVector' and name == 'CCD1':
                                for blob in el.findall('oneBLOB'):
                                    if blob.get('name') != 'CCD1':continue
                                    encoded = ''.join((blob.text or '').split())
                                    if len(encoded) > MAX_BYTES * 1.4:raise ValueError('stream-frame-too-large')
                                    raw = base64.b64decode(encoded, validate=True)
                                    bx=max(1,values.get(('CCD_BINNING','HOR_BIN'),1));by=max(1,values.get(('CCD_BINNING','VER_BIN'),1))
                                    width=values.get(('CCD_STREAM_FRAME','WIDTH')) or values.get(('CCD_FRAME','WIDTH'),0)//bx
                                    height=values.get(('CCD_STREAM_FRAME','HEIGHT')) or values.get(('CCD_FRAME','HEIGHT'),0)//by
                                    frame=jpeg_frame(raw,blob.get('format',''),width,height)
                                    self.sequence+=1;self.latest=(self.sequence,int(time.time()*1000),frame,time.monotonic())
                                    self.frame_times.append(time.monotonic())
                        el.clear()
                        root.clear()
                        outstanding = 0
        except (OSError, ValueError, ET.ParseError, ConnectionError, ImportError) as error:
            if not self.stop_event.is_set():
                self.error = str(error) if str(error).startswith('stream-') else 'live-stream-unavailable'
        except Exception:
            if not self.stop_event.is_set():self.error='stream-format-unsupported'
        finally:
            self.active = False
            self.ready.set()
            self.sock = None
