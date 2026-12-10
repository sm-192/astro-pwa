"""PWA adapter: IPC only, no I2C and no physical cut endpoint."""
import hmac
import json
import secrets
import threading
from power.client import status,request,shutting_down
from power.config import RUNTIME
from camera_control import CameraError


class PowerBridge:
    def snapshot(self):return status()
    def command(self,action,body):
        if action!='shutdown':raise CameraError('action-denied',404)
        if not isinstance(body,dict) or set(body)!={'requestId','confirm'} or body.get('confirm')!='DESLIGAR':raise CameraError('shutdown-confirmation-required',400)
        if not isinstance(body['requestId'],str) or not 16<=len(body['requestId'])<=80:raise CameraError('invalid-request',400)
        try:result=request('shutdown',body)
        except OSError:raise CameraError('power-service-unavailable',503) from None
        except ValueError:raise CameraError('power-command-rejected',409) from None
        if not result.get('accepted'):raise CameraError('power-shutdown-disabled',409)
        return result


def authorized_prepare(token):
    if not shutting_down() or not isinstance(token,str) or len(token)!=64:return False
    try:return hmac.compare_digest(token,(RUNTIME/'prepare-token').read_text().strip())
    except OSError:return False


def prepare_operations(camera,mount,polar,alignment):
    # Called only by the local service with its private token + inhibition marker.
    # No start/park/Home commands. Standalone daemon also issues fixed INDI stops.
    polar.cancel.set();alignment.cancel.set();mount.cancel.set()
    failures=[]
    if not camera.lock.acquire(timeout=4):return dict(ok=False,failures=['camera-controller-busy'])
    try:
        if camera.live:
            try:camera.stop_live()
            except Exception:failures.append('live-stop')
        if camera.run and not camera.run.get('finished'):
            try:
                camera.bus.bind()
                if camera.bus.owner==camera.run.get('owner'):camera.bus.capture('abort')
                else:failures.append('capture-owner-changed')
            except Exception:failures.append('capture-abort')
        try:
            if camera.run:camera.persist_session('shutdown')
        except Exception:failures.append('capture-state-save')
    finally:camera.lock.release()
    return dict(ok=not failures,failures=failures)
