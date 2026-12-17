"""Select only the isolated OnStep driver via the existing INDI FIFO.

Never connects hardware, opens serial ports or restarts the INDI server.
Connected/busy devices are never replaced automatically.
"""
import argparse,json,os,signal,stat,time,fcntl
from contextlib import contextmanager
from pathlib import Path
from power.indi import inventory

BINARY=Path('/usr/local/libexec/astroberry/indi_lx200_OnStep')
FIFO=Path('/tmp/indiFIFO')
LOCKFILE=Path('/run/astro-onstep-priority/selector.lock')
LEGACY={'indi_lx200_OnStep','/usr/bin/indi_lx200_OnStep'}

@contextmanager
def activation_lock():
    fd=os.open(LOCKFILE,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX);yield
    finally:os.close(fd)

def processes():
    found=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            if p.stat().st_uid!=os.getuid():continue
            args=(p/'cmdline').read_bytes().split(b'\0')
            first=args[0].decode()
            if Path(first).name=='indi_lx200_OnStep':found.append(dict(pid=int(p.name),command=first,exe=os.readlink(p/'exe')))
        except (OSError,UnicodeError):pass
    return found

def fifo(command):
    if '\n' in command or '\r' in command or len(command)>512:raise ValueError('invalid-fifo-command')
    fd=os.open(FIFO,os.O_WRONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        info=os.fstat(fd)
        if not stat.S_ISFIFO(info.st_mode) or info.st_uid!=os.getuid():raise ValueError('unexpected-indi-fifo')
        os.write(fd,(command+'\n').encode())
    finally:os.close(fd)

def disconnected(vectors):
    names=[n for (n,p),v in vectors.items() if p=='DRIVER_INFO' and v['values'].get('DRIVER_EXEC')=='indi_lx200_OnStep']
    if len(names)!=1:return False
    n=names[0]
    if vectors.get((n,'CONNECTION'),{}).get('values',{}).get('CONNECT')!='Off':return False
    if any(p=='CCD_EXPOSURE' and v.get('state')=='Busy' for (_,p),v in vectors.items()):return False
    if any(p in ['EQUATORIAL_EOD_COORD','ABS_ROTATOR_ANGLE'] and v.get('state')=='Busy' for (_,p),v in vectors.items()):return False
    for p in ['TELESCOPE_MOTION_NS','TELESCOPE_MOTION_WE']:
        if 'On' in vectors.get((n,p),{}).get('values',{}).values():return False
    return vectors.get((n,'TELESCOPE_TRACK_STATE'),{}).get('values',{}).get('TRACK_ON')!='On'

def select_driver(target,allowed):
    if Path('/run/astro-power/shutdown-requested').exists():return 'shutdown-inhibited'
    target=str(target);target_exe=str(Path(target).resolve());current=processes()
    if len(current)!=1:return 'waiting-single-onstep'
    old=current[0]
    if old['exe']==target_exe:return 'active'
    if old['command'] not in allowed:return 'waiting-known-driver'
    if not disconnected(inventory(wait_seconds=2)):return 'waiting-disconnected-idle'
    fifo('stop '+old['command'])
    deadline=time.monotonic()+5
    while any(p['pid']==old['pid'] for p in processes()):
        if time.monotonic()>=deadline:raise RuntimeError('old-driver-did-not-exit')
        time.sleep(.1)
    if Path('/run/astro-power/shutdown-requested').exists():return 'shutdown-inhibited'
    fifo('start '+target)
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if any(p['exe']==target_exe for p in processes()):return 'activated-disconnected'
        time.sleep(.1)
    # Preserve a usable installation if the isolated executable fails to start.
    if not processes():fifo('start '+old['command'])
    raise RuntimeError('driver-start-failed-original-restored')

def ensure():
    with activation_lock():
        info=BINARY.stat()
        if BINARY.is_symlink() or info.st_uid!=0 or info.st_mode&0o022 or not stat.S_ISREG(info.st_mode):raise ValueError('untrusted-priority-binary')
        return select_driver(BINARY,LEGACY|{str(BINARY)})

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['ensure','watch','rollback']);args=parser.parse_args()
    if args.action=='rollback':
        with activation_lock():print(select_driver('/usr/bin/indi_lx200_OnStep',{str(BINARY)}))
        return
    if args.action=='ensure':print(ensure());return
    stopping=False
    def stop(*_):
        nonlocal stopping
        stopping=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop);previous=None
    while not stopping:
        try:state=ensure()
        except (OSError,ValueError,RuntimeError):state='waiting-safe-activation'
        if state!=previous:print('OnStep priority:',state,flush=True);previous=state
        for _ in range(25):
            if stopping:break
            time.sleep(.2)

if __name__=='__main__':main()
