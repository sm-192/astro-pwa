import time

GPS_COMMANDS={0:0x10,2:0x11,3:0x12}
MOUNT_COMMANDS={0:0x20,1:0x21,2:0x22}
COMMANDS={1,2,*GPS_COMMANDS.values(),*MOUNT_COMMANDS.values()}


def decode(data):
    if len(data)!=5 or any(type(x) is not int or not 0<=x<=255 for x in data):raise ValueError('invalid-five-byte-telemetry')
    power,lo,hi,gps,mount=data
    mv=lo|(hi<<8)
    if power not in [0,1,2] or gps not in [0,1,2] or mount not in [0,1,2] or not 6000<=mv<=15000:raise ValueError('invalid-telemetry-values')
    return dict(power=power,battery_mv=mv,gps=gps,mount=mount)


class RawBus:
    def __init__(self,c):
        if c['mode']!='real':raise ValueError('real-mode-required-for-I2C')
        from smbus2 import SMBus,i2c_msg
        self.msg=i2c_msg;self.bus=SMBus(c['bus']);self.address=c['address'];self.power_enabled=c['real_shutdown']
    def read(self):
        msg=self.msg.read(self.address,5);self.bus.i2c_rdwr(msg)
        return list(msg)
    def write(self,command):
        if command not in COMMANDS:raise ValueError('command-denied')
        if command in [1,2] and not self.power_enabled:raise ValueError('physical-shutdown-disabled')
        # No SMBus register byte, no block-length prefix: exactly one raw byte.
        self.bus.i2c_rdwr(self.msg.write(self.address,[command]))
    def close(self):self.bus.close()


class MockBus:
    def __init__(self,c,clock=time.monotonic):
        self.c=c;self.clock=clock;self.connected=False;self.mv=11700;self.power=0
        self.gps=0;self.mount=0;self.writes=[];self.low_since=None;self.cut_at=None;self.failures=0
    def read(self):
        if not self.connected or self.failures:
            if self.failures:self.failures-=1
            raise OSError('simulated-board-unavailable')
        now=self.clock()
        if self.mv<self.c['firmware_low_mv']:
            if self.low_since is None:self.low_since=now
            if now-self.low_since>=self.c['firmware_low_seconds'] and self.power==0:self.power=1
        else:self.low_since=None
        return [self.power,self.mv&255,self.mv>>8,self.gps,self.mount]
    def write(self,command):
        if not self.connected:raise OSError('simulated-board-unavailable')
        if command not in COMMANDS:raise ValueError('command-denied')
        self.writes.append(command)
        if command==1:self.power=1
        elif command==2:self.power=2;self.cut_at=self.clock()+30
        elif command in GPS_COMMANDS.values():self.gps={16:0,17:1,18:2}[command]
        elif command in MOUNT_COMMANDS.values():self.mount=command-32
    def close(self):pass
