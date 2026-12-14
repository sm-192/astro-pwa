"""Compile the actual firmware with fake Arduino registers; never touch hardware."""
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = root / 'firmware/power-control/src/main.cpp'
compiler = shutil.which('g++')
assert compiler, 'Native g++ required for this fixture; no package is installed automatically'

arduino = r'''
#pragma once
#include <cstdint>
#include <cstring>
#include <vector>
#include <cstddef>
#define F(x) x
#define _BV(x) (1U << (x))
constexpr uint8_t LOW=0,HIGH=1,INPUT=0,OUTPUT=1,INPUT_PULLUP=2,DEFAULT=0;
constexpr uint8_t A3=17,A4=18,A5=19,PD2=2,PD3=3,WGM21=1,OCIE2A=1,OCF2A=1,CS21=1;
inline volatile uint8_t PORTD=0,TCCR2A=0,TCCR2B=0,TCNT2=0,OCR2A=0,TIFR2=0,TIMSK2=0;
inline uint8_t pinLevels[32]={};
inline unsigned long fakeMillis=0;
inline unsigned long millis(){return fakeMillis;}
inline void delay(unsigned long n){fakeMillis+=n;}
inline void pinMode(uint8_t,uint8_t){}
inline void digitalWrite(uint8_t pin,uint8_t level){pinLevels[pin]=level;}
inline uint8_t digitalRead(uint8_t pin){return pinLevels[pin];}
inline int analogRead(uint8_t){return 333;}
inline void analogReference(uint8_t){}
struct FakeSerial {
 void begin(unsigned long){} void flush(){} int available(){return 0;} int read(){return 0;}
 template<class... T>void print(T...){} template<class... T>void println(T...){}
};
inline FakeSerial Serial;
'''
wire = r'''
#pragma once
#include "Arduino.h"
struct FakeWire {
 std::vector<uint8_t> bytes;
 void begin(uint8_t){} void end(){}
 void onReceive(void(*)(int)){} void onRequest(void(*)()){}
 int available(){return 0;} int read(){return 0;}
 void write(const uint8_t* p,size_t n){bytes.assign(p,p+n);}
};
inline FakeWire Wire;
'''
harness = r'''
#include <cassert>
#include "FIRMWARE_SOURCE"

void expectPwm(uint8_t red,uint8_t green){
 assert(gpsRedDuty==red && gpsGreenDuty==green);
}
int main(){
 static_assert(PIN_GPS_RED==3 && PIN_GPS_GREEN==2);
 static_assert(BAT_LOW_MV==9600 && BAT_LOW_TIME==10000 && CUT_DELAY==30000);
 startGpsPwm();
 assert(TCCR2A==_BV(WGM21) && TCCR2B==_BV(CS21) && OCR2A==61);
 assert(TIMSK2==_BV(OCIE2A));
 // The actual ISR must preserve every non-GPS bit in PORTD, including power/relay.
 PORTD=0xe3;const uint8_t outside=PORTD & ~GPS_PORT_MASK;
 setGpsLevels(255,96);expectPwm(32,12);
 unsigned redOn=0,greenOn=0;
 for(int i=0;i<32;++i){
  TIMER2_COMPA_vect();
  redOn+=bool(PORTD&_BV(PD3));greenOn+=bool(PORTD&_BV(PD2));
  assert((PORTD & ~GPS_PORT_MASK)==outside);
 }
 assert(redOn==32 && greenOn==12 && gpsPwmPhase==0);
 setGpsLevels(0,0);
 for(int i=0;i<32;++i){TIMER2_COMPA_vect();assert(!(PORTD&GPS_PORT_MASK));}
 // 2D blinks both calibrated channels together; 3D remains solid green.
 powerState=POWER_RUNNING;processCommand(0x11);
 fakeMillis=500;updateLEDs();expectPwm(32,12);assert(pinLevels[PIN_POWER_LED]==HIGH);
 fakeMillis=1000;updateLEDs();expectPwm(0,0);
 processCommand(0x12);updateLEDs();expectPwm(0,32);
 processCommand(0x10);fakeMillis=500;updateLEDs();expectPwm(32,0);
 fakeMillis=1000;updateLEDs();expectPwm(0,0);
 // I2C telemetry and mount mappings stay V0.4 compatible.
 batteryMV=11816;processCommand(0x11);processCommand(0x21);requestEvent();
 assert((Wire.bytes==std::vector<uint8_t>{0,40,46,1,1}));
 updateLEDs();assert(pinLevels[PIN_MOUNT_LED]==HIGH);
 processCommand(0x22);fakeMillis=250;updateLEDs();assert(pinLevels[PIN_MOUNT_LED]==HIGH);
 fakeMillis=500;updateLEDs();assert(pinLevels[PIN_MOUNT_LED]==LOW);
 requestShutdown();assert(powerState==POWER_SHUTDOWN_REQUESTED);
 fakeMillis=250;updateLEDs();assert(pinLevels[PIN_POWER_LED]==HIGH);
 fakeMillis=500;updateLEDs();assert(pinLevels[PIN_POWER_LED]==LOW);
 // Stop disables the timer and drives both LEDs low before relay cutoff.
 setGpsLevels(255,255);TIMER2_COMPA_vect();stopGpsPwm();
 assert(TCCR2B==0 && !(TIMSK2&_BV(OCIE2A)) && !(PORTD&GPS_PORT_MASK));
 expectPwm(0,0);
}
'''.replace('FIRMWARE_SOURCE', source.as_posix())

with tempfile.TemporaryDirectory(prefix='astro-power-firmware-') as temp:
    tmp = Path(temp)
    (tmp / 'util').mkdir()
    (tmp / 'avr').mkdir()
    (tmp / 'Arduino.h').write_text(arduino)
    (tmp / 'Wire.h').write_text(wire)
    (tmp / 'util/atomic.h').write_text(
        '#pragma once\n#define ATOMIC_RESTORESTATE 0\n'
        '#define ATOMIC_BLOCK(x) for(bool once=true;once;once=false)\n')
    (tmp / 'avr/interrupt.h').write_text('#pragma once\n#define ISR(vector) void vector()\n')
    (tmp / 'fixture.cpp').write_text(harness)
    binary = tmp / 'fixture'
    subprocess.run([compiler, '-std=c++17', '-DF_CPU=8000000UL', '-I', str(tmp),
                    '-include', str(tmp / 'Arduino.h'), str(tmp / 'fixture.cpp'),
                    '-o', str(binary)], check=True, timeout=30)
    subprocess.run([str(binary)], check=True, timeout=5)
print('PASS actual firmware fixture: Timer2 PWM balance/port isolation, blinking 2D, solid 3D, unchanged V0.4/power/mount, PWM stops before cut; no hardware')
