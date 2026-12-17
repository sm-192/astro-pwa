"""Small fixed shutdown reports. No tokens, coordinates or raw process output."""
import json,os,time
from pathlib import Path

STATE=Path('/var/lib/astro-power')
FIELDS={'phase','reason','attempt','stage','error'}

def record_shutdown(value,directory=STATE):
    report={k:v for k,v in value.items() if k in FIELDS}
    report.update(schemaVersion=1,recordedAt=time.time(),monotonic=time.monotonic())
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    names=['last-shutdown.json']+(['last-failure.json'] if report.get('phase')=='failed' else [])
    for name in names:
        path=directory/name;temporary=path.with_suffix('.tmp')
        with temporary.open('w') as f:
            os.chmod(temporary,0o640);json.dump(report,f,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(temporary,path)
    fd=os.open(directory,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def previous_shutdown(directory=STATE):
    try:
        path=Path(directory)/'last-shutdown.json'
        if path.stat().st_size>4096:return None
        value=json.loads(path.read_text())
        if value.get('schemaVersion')!=1:return None
        return {k:v for k,v in value.items() if k in FIELDS|{'schemaVersion','recordedAt'}}
    except (OSError,ValueError,TypeError):return None
