"""Per-operation focus lease. Parent loss/timeout aborts focus, never starts it."""
import json
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from xml.sax.saxutils import quoteattr


def wait_lease(fd, seconds):
    deadline = time.monotonic()+seconds
    while True:
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            return False
        ready, _, _ = select.select([fd], [], [], min(remaining, 1))
        if ready:
            return os.read(fd, 1) == b'D'


def stop(config):
    # Never target an activatable name or a newly started KStars instance.
    if config.get('owner') and config.get('train'):
        try:
            import dbus
            bus = dbus.SessionBus(private=True)
            try:
                if str(bus.get_name_owner('org.kde.kstars')) == config['owner']:
                    obj = bus.get_object(config['owner'], '/KStars/Ekos/Focus', introspect=False)
                    obj.abort(config['train'], dbus_interface='org.kde.kstars.Ekos.Focus', timeout=2)
            finally:
                bus.close()
        except Exception:
            pass
    name = config['focuser']
    xml = '<newSwitchVector device='+quoteattr(name)+' name="FOCUS_ABORT_MOTION"><oneSwitch name="ABORT">On</oneSwitch></newSwitchVector>\n'
    for _ in range(3):
        try:
            with socket.create_connection(('127.0.0.1', 7624), timeout=1) as connection:
                connection.sendall(xml.encode())
        except OSError:
            pass
        time.sleep(.2)


class FocusLease:
    def __init__(self, focuser, seconds, owner=None, train=None):
        self.writer = None
        reader, writer = os.pipe()
        ready_reader, ready_writer = os.pipe()
        try:
            data = json.dumps(dict(focuser=focuser, owner=owner, train=train, seconds=seconds))
            self.process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(reader), data, str(ready_writer)],
                pass_fds=(reader, ready_writer), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os.close(ready_writer)
            ready_writer = None
            if not select.select([ready_reader], [], [], 3)[0] or os.read(ready_reader, 1) != b'R':
                raise RuntimeError('focus-watchdog-unavailable')
            self.writer = writer
            threading.Thread(target=self.process.wait, daemon=True, name='focus-lease-reaper').start()
        except Exception:
            try:
                os.write(writer, b'D')
            except OSError:
                pass
            os.close(writer)
            raise
        finally:
            os.close(reader)
            os.close(ready_reader)
            if ready_writer is not None:
                os.close(ready_writer)

    def complete(self):
        if self.writer is not None:
            try:
                os.write(self.writer, b'D')
            except OSError:
                pass
            finally:
                os.close(self.writer)
                self.writer = None

    def abandon(self):
        if self.writer is not None:
            os.close(self.writer)
            self.writer = None


if __name__ == '__main__':
    fd = int(sys.argv[1])
    config = json.loads(sys.argv[2])
    def terminate(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        stop(config)
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, terminate)
    ready = int(sys.argv[3])
    os.write(ready, b'R')
    os.close(ready)
    if not wait_lease(fd, float(config['seconds'])):
        stop(config)
