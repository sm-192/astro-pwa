"""Independent focus timeout/parent-loss fixture. Stop transport is mocked."""
from pathlib import Path
import os
import sys
import types
from unittest.mock import patch, MagicMock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'integration'))
from focus_watchdog import wait_lease, stop
assert sys.platform.startswith('linux')
for message, expected in [(b'D', True), (b'', False)]:
    reader, writer = os.pipe()
    try:
        if message:
            os.write(writer, message)
        os.close(writer)
        assert wait_lease(reader, 1) is expected
    finally:
        os.close(reader)
reader, writer = os.pipe()
try:
    assert wait_lease(reader, .02) is False
finally:
    os.close(reader); os.close(writer)
bus = MagicMock(); bus.get_name_owner.return_value = ':1.3'
connection = MagicMock(); connection.__enter__.return_value = connection
with patch.dict(sys.modules, dbus=types.SimpleNamespace(SessionBus=lambda **_: bus)), \
     patch('focus_watchdog.socket.create_connection', return_value=connection), \
     patch('focus_watchdog.time.sleep'):
    stop(dict(owner=':1.3', train='Focus', focuser='OnStep'))
    bus.get_object.return_value.abort.assert_called_once()
    assert connection.sendall.call_count == 3
    assert all(b'FOCUS_ABORT_MOTION' in call.args[0] and b'ABS_FOCUS_POSITION' not in call.args[0]
               and b'TELESCOPE_' not in call.args[0] for call in connection.sendall.call_args_list)
    bus.reset_mock(); bus.get_name_owner.return_value = ':1.4'
    stop(dict(owner=':1.3', train='Focus', focuser='OnStep'))
    bus.get_object.assert_not_called()
print('PASS: watchdog foco; timeout/EOF abortam, conclusao dispensa, owner e comandos restritos')
