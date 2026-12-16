"""Separate-process watchdog with fake loopback INDI only; no hardware/BlueZ."""
from pathlib import Path
import sys,json,multiprocessing,socket,tempfile,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
import mount_bluetooth_service as broker

with tempfile.TemporaryDirectory(prefix='astro-mount-watchdog-') as tmp:
    root=Path(tmp);listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen();listener.settimeout(3)
    target=listener.getsockname();original=socket.create_connection
    def child():
        broker.RUNTIME=root/'run'
        broker.socket.create_connection=lambda address,timeout=1:original(target,timeout=timeout)
        broker.main()
    process=multiprocessing.get_context('fork').Process(target=child);process.start()
    try:
        path=root/'run/control.sock'
        for _ in range(100):
            if path.exists():break
            time.sleep(.02)
        def request(action,data):
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
                client.settimeout(3);client.connect(str(path));client.sendall(json.dumps(dict(action=action,data=data)).encode()+b'\n')
                return json.loads(client.recv(8192))
        assert request('lease',dict(device='fixture-onstep',seconds=1000)).get('error')=='invalid-motor-lease'
        start=time.monotonic()
        assert request('lease',dict(device='fixture-onstep',seconds=.4))['independentWatchdog']
        # Client/PWA is absent now. The independent broker must still emit stop.
        connection,_=listener.accept()
        with connection:payload=connection.recv(8192)
        assert .3<=time.monotonic()-start<2
        assert b'TELESCOPE_ABORT_MOTION' in payload and b'TRACK_OFF' in payload
        assert b'MOTION_NORTH' in payload and b'MOTION_EAST' in payload
        assert b'>On</oneSwitch>' in payload  # ABORT/TRACK_OFF only.
        time.sleep(.05)
        assert request('lease',dict(device='fixture-onstep',seconds=31)).get('error')=='invalid-motor-lease'
        assert request('lease',dict(device='fixture-onstep',seconds=30))['ok']
        assert request('lease-stop',{})['ok']
        connection,_=listener.accept()
        with connection:assert b'TRACK_OFF' in connection.recv(8192)
        reserved=request('lease',dict(device='fixture-onstep',seconds=.4,reserve=True))
        assert reserved['token']
        time.sleep(.2)
        start=time.monotonic();assert request('lease-activate',dict(token=reserved['token']))['ok']
        connection,_=listener.accept()
        with connection:assert b'TRACK_OFF' in connection.recv(8192)
        assert .3<=time.monotonic()-start<2
    finally:
        process.terminate();process.join(3)
        if process.is_alive():process.kill();process.join()
        listener.close()
print('PASS separate-process watchdog: expires after client leaves, fixed stop-only vectors, bounded lease, explicit cancellation; fake INDI only')
