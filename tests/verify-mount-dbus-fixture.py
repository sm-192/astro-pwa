"""Real D-Bus/qdbus transport against a private fake object, never KStars."""
from pathlib import Path
import sys,multiprocessing
assert sys.platform.startswith('linux'),'Run on Pi with existing system D-Bus libraries'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'integration'))
from mount_control import MountBus,IFACE,PATH,vector


def fake(connection):
    import dbus,dbus.service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    DBusGMainLoop(set_as_default=True)
    bus=dbus.SessionBus(private=True)
    class Object(dbus.service.Object):
        def __init__(self):
            super().__init__(bus,PATH);self.limits=[15.,85.];self.enabled=False
        @dbus.service.method('org.freedesktop.DBus.Properties',in_signature='ss',out_signature='v')
        def Get(self,interface,name):
            if name=='equatorialCoords':return dbus.Array([5.5,-5.],signature='d')
            if name=='altitudeLimits':return dbus.Array(self.limits,signature='d')
            if name=='altitudeLimitsEnabled':return dbus.Boolean(self.enabled)
            raise ValueError(name)
        @dbus.service.method('org.freedesktop.DBus.Properties',in_signature='ssv',out_signature='')
        def Set(self,interface,name,value):
            assert interface==IFACE
            if name=='altitudeLimits':self.limits=list(map(float,value))
            elif name=='altitudeLimitsEnabled':self.enabled=bool(value)
            else:raise ValueError(name)
        @dbus.service.method(IFACE,in_signature='dd',out_signature='b')
        def slew(self,ra,dec):return True
        @dbus.service.method(IFACE,in_signature='',out_signature='b')
        def abort(self):return True
    obj=Object();connection.send(bus.get_unique_name());GLib.MainLoop().run()


if __name__=='__main__':
    parent,child=multiprocessing.Pipe();process=multiprocessing.Process(target=fake,args=(child,));process.start()
    try:
        assert parent.poll(10),'Fixture did not start';owner=parent.recv()
        assert owner.startswith(':')
        bus=MountBus();bus.owner=owner # Never call bind(), which targets actual KStars.
        bus.mount_contract()
        raw=bus.prop(PATH,IFACE,'equatorialCoords');assert vector(raw,2)==[5.5,-5.],repr(raw)
        bus.limits(20,85)
        assert vector(bus.prop(PATH,IFACE,'altitudeLimits'),2)==[20,85]
        assert bus.prop(PATH,IFACE,'altitudeLimitsEnabled')=='true'
        assert bus.mount('slew',5.5,-5)=='true' and bus.mount('abort')=='true'
        print('PASS typed D-Bus arrays, qdbus native methods and ssv property writes against isolated fake object; no KStars/hardware')
    finally:process.terminate();process.join(3)
