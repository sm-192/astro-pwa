"""Only the system-shutdown hook may authorize physical cut, never an HTTP route."""
import fcntl
import os
from pathlib import Path
from .config import load_config,RUNTIME
from .protocol import RawBus,decode


def final_stage():
    try:return Path('/proc/1/comm').read_text().strip().startswith('systemd-shutdow')
    except OSError:return False


def late_cut(action,config_path=None,factory=RawBus,runtime=RUNTIME):
    # Check action BEFORE config/importing smbus/opening I2C. Reboot cannot cut.
    if action!='poweroff':return 'skipped-'+action
    c=load_config() if config_path is None else load_config(config_path)
    if c['mode']!='real' or not c['real_shutdown'] or not c['board_enabled']:return 'cut-disabled'
    if os.geteuid()!=0:raise PermissionError('late-cut-requires-root')
    if not final_stage():return 'not-final-system-shutdown'
    runtime.mkdir(parents=True,exist_ok=True)
    with (runtime/'i2c.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (runtime/'cut-sent').exists():return 'already-authorized'
        bus=factory(c)
        try:
            state=decode(bus.read())['power']
            if state==2:return 'already-authorized-by-mcu'
            if state==0:bus.write(1)  # Linux-initiated poweroff: request then authorize.
            bus.write(2)  # The ONLY production path that sends 02, after services stop.
            (runtime/'cut-sent').write_text('V0.4 late poweroff authorization\n')
        finally:bus.close()
    return 'cut-authorized-30-seconds'
