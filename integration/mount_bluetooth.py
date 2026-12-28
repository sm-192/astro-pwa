#!/usr/bin/env python3
"""Privileged fixed BlueZ/RFCOMM helper. No motor, serial, INDI or shell commands."""
import json,re,subprocess,sys,time

BLUEZ='org.bluez';SPP='00001101-0000-1000-8000-00805f9b34fb'

def run(args,timeout=5):
    p=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if p.returncode:raise ValueError('bluetooth-command-failed')
    return p.stdout

def managed(bus):
    import dbus
    return dbus.Interface(bus.get_object(BLUEZ,'/'),'org.freedesktop.DBus.ObjectManager').GetManagedObjects(timeout=3)

def select(objects,address=None):
    devices=[]
    for path,interfaces in objects.items():
        d=interfaces.get('org.bluez.Device1')
        if d and str(d.get('Name','')).upper()=='ONSTEPX':
            if address is None or str(d['Address'])==address:devices.append((str(path),d))
    if len(devices)!=1:raise ValueError('select-one-onstepx')
    return devices[0]

def status(bus):
    objects=managed(bus)
    adapters=[(p,i['org.bluez.Adapter1']) for p,i in objects.items() if 'org.bluez.Adapter1' in i]
    devices=[]
    for path,interfaces in objects.items():
        d=interfaces.get('org.bluez.Device1')
        if d and str(d.get('Name','')).upper()=='ONSTEPX':
            devices.append(dict(name='ONSTEPX',address=str(d['Address']),paired=bool(d.get('Paired')),trusted=bool(d.get('Trusted')),connected=bool(d.get('Connected'))))
    return dict(available=True,powered=any(a.get('Powered') for _,a in adapters),devices=devices,
                rfcomm=run(['/usr/bin/rfcomm','-a']).strip().startswith('rfcomm0:'))

def pair(bus,path,pin):
    import dbus,dbus.service
    from gi.repository import GLib
    class Agent(dbus.service.Object):
        def allowed(self,device):
            if str(device)!=path:raise dbus.exceptions.DBusException('Rejected',name='org.bluez.Error.Rejected')
        @dbus.service.method('org.bluez.Agent1',in_signature='',out_signature='')
        def Release(self):pass
        @dbus.service.method('org.bluez.Agent1',in_signature='o',out_signature='s')
        def RequestPinCode(self,device):
            self.allowed(device)
            if not pin:raise dbus.exceptions.DBusException('PIN required',name='org.bluez.Error.Rejected')
            return pin
        @dbus.service.method('org.bluez.Agent1',in_signature='o',out_signature='u')
        def RequestPasskey(self,device):
            self.allowed(device)
            if not pin.isdigit() or len(pin)>6:raise dbus.exceptions.DBusException('Passkey required',name='org.bluez.Error.Rejected')
            return dbus.UInt32(int(pin))
        @dbus.service.method('org.bluez.Agent1',in_signature='ou',out_signature='')
        def RequestConfirmation(self,device,key):self.allowed(device)
        @dbus.service.method('org.bluez.Agent1',in_signature='o',out_signature='')
        def RequestAuthorization(self,device):self.allowed(device)
        @dbus.service.method('org.bluez.Agent1',in_signature='os',out_signature='')
        def AuthorizeService(self,device,uuid):
            self.allowed(device)
            if str(uuid).lower()!=SPP:raise dbus.exceptions.DBusException('Rejected',name='org.bluez.Error.Rejected')
        @dbus.service.method('org.bluez.Agent1',in_signature='',out_signature='')
        def Cancel(self):pass
    agent_path='/org/astroberry/OnStepAgent';agent=Agent(bus,agent_path)
    manager=dbus.Interface(bus.get_object(BLUEZ,'/org/bluez'),'org.bluez.AgentManager1')
    device=dbus.Interface(bus.get_object(BLUEZ,path),'org.bluez.Device1');loop=GLib.MainLoop();result=[]
    def done(error=None):result.append(error);loop.quit()
    manager.RegisterAgent(agent_path,'KeyboardOnly',timeout=3)
    timer=GLib.timeout_add_seconds(32,lambda:(done('pairing-timeout'),False)[1])
    try:
        device.Pair(reply_handler=lambda:done(),error_handler=lambda e:done('pairing-failed'),timeout=30)
        loop.run()
        if not result or result[0]:
            try:device.CancelPairing(timeout=2)
            except Exception:pass
            raise ValueError(result[0] if result else 'pairing-failed')
    finally:
        if result and result[0]!='pairing-timeout':GLib.source_remove(timer)
        manager.UnregisterAgent(agent_path,timeout=3);agent.remove_from_connection()

def execute(action,data,bus):
    import dbus
    if action=='status':return status(bus)
    objects=managed(bus)
    adapters=[str(p) for p,i in objects.items() if 'org.bluez.Adapter1' in i]
    if len(adapters)!=1:raise ValueError('select-one-adapter')
    adapter=dbus.Interface(bus.get_object(BLUEZ,adapters[0]),'org.bluez.Adapter1')
    if action in ['pair','bind']:
        ap=dbus.Interface(bus.get_object(BLUEZ,adapters[0]),'org.freedesktop.DBus.Properties')
        if not ap.Get('org.bluez.Adapter1','Powered',timeout=3):ap.Set('org.bluez.Adapter1','Powered',True,timeout=3)
    if action=='scan':
        props=dbus.Interface(bus.get_object(BLUEZ,adapters[0]),'org.freedesktop.DBus.Properties')
        if not props.Get('org.bluez.Adapter1','Powered',timeout=3):props.Set('org.bluez.Adapter1','Powered',True,timeout=3)
        existing=bool(props.Get('org.bluez.Adapter1','Discovering',timeout=3))
        if not existing:adapter.StartDiscovery(timeout=3)
        try:time.sleep(6)
        finally:
            if not existing:adapter.StopDiscovery(timeout=3)
        return status(bus)
    address=data.get('address')
    if address is not None and not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}',address):raise ValueError('invalid-address')
    path,device=select(objects,address)
    props=dbus.Interface(bus.get_object(BLUEZ,path),'org.freedesktop.DBus.Properties')
    if action=='forget':
        if not address or not device.get('Paired'):raise ValueError('select-one-onstepx')
        if device.get('Connected'):raise ValueError('disconnect-onstep-first')
        adapter.RemoveDevice(dbus.ObjectPath(path),timeout=5)
        result=status(bus)
        if any(d['address']==address and d['paired'] for d in result['devices']):
            raise ValueError('forget-unconfirmed')
        return result
    if action=='pair':
        pin=data.get('pin','')
        if not isinstance(pin,str) or len(pin)>16 or any(ord(x)<32 or ord(x)>126 for x in pin):raise ValueError('invalid-pin')
        if not device.get('Paired'):pair(bus,path,pin)
        props.Set('org.bluez.Device1','Trusted',True,timeout=3)
    elif action=='bind':
        if not device.get('Paired'):raise ValueError('pair-onstepx-first')
        props.Set('org.bluez.Device1','Trusted',True,timeout=3)
        output=run(['/usr/bin/rfcomm','-a'])
        bound=re.search(r'^rfcomm0:\s+([0-9A-F:]+)\s+channel\s+(\d+)',output,re.M|re.I)
        if bound:
            if bound[1].upper()!=str(device['Address']).upper():raise ValueError('rfcomm-owned-by-another-device')
        else:
            sdp=run(['/usr/bin/sdptool','search','--bdaddr',str(device['Address']),'SP'],timeout=12)
            channels=re.findall(r'Channel:\s*(\d+)',sdp)
            if len(channels)!=1 or not 1<=int(channels[0])<=30:raise ValueError('serial-profile-not-found')
            run(['/usr/bin/rfcomm','bind','0',str(device['Address']),channels[0]])
    elif action=='disconnect':
        try:dbus.Interface(bus.get_object(BLUEZ,path),'org.bluez.Device1').Disconnect(timeout=5)
        except dbus.exceptions.DBusException as e:
            if e.get_dbus_name()!='org.bluez.Error.NotConnected':raise
    else:raise ValueError('action-denied')
    return status(bus)

def main():
    try:
        if len(sys.argv)!=2 or sys.argv[1] not in ['status','scan','pair','forget','bind','disconnect']:raise ValueError('action-denied')
        raw=sys.stdin.buffer.read(4097)
        if len(raw)>4096:raise ValueError('request-too-large')
        data=json.loads(raw or b'{}')
        if not isinstance(data,dict) or set(data)-{'address','pin'}:raise ValueError('invalid-request')
        import dbus
        from dbus.mainloop.glib import DBusGMainLoop
        DBusGMainLoop(set_as_default=True)
        result=execute(sys.argv[1],data,dbus.SystemBus())
    except Exception as e:result=dict(error=str(e) if isinstance(e,ValueError) else 'bluetooth-unavailable')
    print(json.dumps(result))
if __name__=='__main__':main()
