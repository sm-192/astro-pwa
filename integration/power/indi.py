"""Fixed loopback INDI reads and shutdown-only stops. Never GoTo/park/Home."""
import socket
import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr


def inventory(device=None,wait_seconds=1.5,ready=None):
    vectors={};parser=ET.XMLPullParser(events=['end']);parser.feed('<root>');total=0
    with socket.create_connection(('127.0.0.1',7624),timeout=.5) as sock:
        request='<getProperties version="1.7"'+(' device='+quoteattr(device) if device else '')+'/>'
        sock.sendall(request.encode());sock.settimeout(.15);end=time.monotonic()+wait_seconds
        while time.monotonic()<end:
            try:chunk=sock.recv(65536)
            except socket.timeout:continue
            if not chunk:break
            total+=len(chunk)
            if total>2000000:raise ValueError('inventory-too-large')
            parser.feed(chunk)
            for _,element in parser.read_events():
                if element.tag.endswith('Vector'):
                    key=(element.get('device'),element.get('name'))
                    previous=vectors.get(key,dict(state=None,values={}))
                    previous['state']=element.get('state',previous['state'])
                    previous['values'].update({x.get('name'):(x.text or '').strip() for x in element})
                    previous.setdefault('labels',{}).update({x.get('name'):x.get('label',x.get('name','')) for x in element if x.get('label')})
                    vectors[key]=previous;element.clear()
            if ready is not None and ready(vectors):break
    return vectors


def mount_state(vectors,name):
    def vector(group):return vectors.get((name,group),dict(state=None,values={}))
    if vector('CONNECTION')['values'].get('CONNECT')!='On':return 0
    eq=vector('EQUATORIAL_EOD_COORD');track=vector('TELESCOPE_TRACK_STATE')
    if eq['state']=='Busy':return 2  # Slew has priority even if tracking is also On.
    if eq['state'] not in ['Idle','Ok']:return 0
    return 1 if track['values'].get('TRACK_ON')=='On' else 0


def stop_devices():
    vectors=inventory();commands=[]
    names={n for n,p in vectors if n}
    for name in names:
        if vectors.get((name,'CONNECTION'),{}).get('values',{}).get('CONNECT')!='On':continue
        binary=vectors.get((name,'DRIVER_INFO'),{}).get('values',{}).get('DRIVER_EXEC','')
        if 'simulator' in (name+' '+binary).lower():continue
        for group,choices in [
            ('CCD_ABORT_EXPOSURE',{'ABORT':'On'}),
            ('CCD_VIDEO_STREAM',{'STREAM_ON':'Off','STREAM_OFF':'On'}),
            ('TELESCOPE_ABORT_MOTION',{'ABORT':'On'}),
            ('TELESCOPE_TRACK_STATE',{'TRACK_ON':'Off','TRACK_OFF':'On'}),
            ('TELESCOPE_MOTION_NS',{'MOTION_NORTH':'Off','MOTION_SOUTH':'Off'}),
            ('TELESCOPE_MOTION_WE',{'MOTION_WEST':'Off','MOTION_EAST':'Off'}),
            ('FOCUS_ABORT_MOTION',{'ABORT':'On'}),('ROTATOR_ABORT_MOTION',{'ABORT':'On'})]:
            known=vectors.get((name,group),{}).get('values',{})
            if choices and set(choices)<=set(known):
                payload='<newSwitchVector device='+quoteattr(name)+' name='+quoteattr(group)+'>'
                payload+=''.join('<oneSwitch name='+quoteattr(k)+'>'+v+'</oneSwitch>' for k,v in choices.items())
                commands.append(payload+'</newSwitchVector>')
    if commands:
        with socket.create_connection(('127.0.0.1',7624),timeout=1) as sock:
            sock.sendall(('\n'.join(commands)+'\n').encode())
        deadline=time.monotonic()+2
        while True:
            latest=inventory();quiet=True
            for name in names:
                connected=vectors.get((name,'CONNECTION'),{}).get('values',{}).get('CONNECT')=='On'
                if not connected:continue
                for group in ['CCD_EXPOSURE','EQUATORIAL_EOD_COORD','ABS_FOCUS_POSITION','REL_FOCUS_POSITION','ABS_ROTATOR_ANGLE']:
                    if (name,group) in vectors and latest.get((name,group),{}).get('state') not in ['Idle','Ok']:quiet=False
                for group,element in [('TELESCOPE_TRACK_STATE','TRACK_ON'),('CCD_VIDEO_STREAM','STREAM_ON'),
                                      ('TELESCOPE_MOTION_NS','MOTION_NORTH'),('TELESCOPE_MOTION_NS','MOTION_SOUTH'),
                                      ('TELESCOPE_MOTION_WE','MOTION_WEST'),('TELESCOPE_MOTION_WE','MOTION_EAST')]:
                    if element in vectors.get((name,group),{}).get('values',{}) and latest.get((name,group),{}).get('values',{}).get(element)!='Off':quiet=False
            if quiet:break
            if time.monotonic()>=deadline:raise TimeoutError('device-stop-unconfirmed')
    return len(commands)
