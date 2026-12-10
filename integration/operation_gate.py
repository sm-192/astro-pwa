"""Exclusive camera/mount workflows; private thread ownership, never HTTP tokens."""
from contextlib import contextmanager
import threading
from power.client import shutting_down
from camera_control import CameraError


class OperationGate:
    def __init__(self):
        self.lock=threading.Lock();self.owner=None;self.local=threading.local()

    def check(self,action):
        if shutting_down():raise CameraError('system-shutting-down')
        with self.lock:
            if self.owner is not None and self.owner!=getattr(self.local,'owner',None):
                raise CameraError('equipment-operation-active')

    @contextmanager
    def hold(self,owner):
        if shutting_down():raise CameraError('system-shutting-down')
        with self.lock:
            if self.owner is not None:raise CameraError('equipment-operation-active')
            self.owner=owner;self.local.owner=owner
        try:yield
        finally:
            with self.lock:self.owner=None;self.local.owner=None
