// Temporary bench firmware for FYSETC E4 with Z-MIN -> PDN jumper.
// No Bluetooth, WiFi, OnStep, EEPROM writes, automatic motion or homing.
#ifndef NATIVE_TEST
#include <Arduino.h>
#include <driver/uart.h>
#include <driver/gpio.h>
#include <soc/gpio_sig_map.h>
#include <rom/gpio.h>
#endif
#include "diagnostic.h"

constexpr int EN=25, STEP=16, DIR=17;
#ifndef NATIVE_TEST
constexpr gpio_num_t PDN=GPIO_NUM_15;
constexpr uart_port_t BUS=UART_NUM_1;
#endif
constexpr uint8_t E0=2;
constexpr uint8_t GCONF=0, GSTAT=1, IFCNT=2, IOIN=6, CURRENT=0x10,
                  MSCNT=0x6A, CHOP=0x6C, DRV_STATUS=0x6F, PWM=0x70;
constexpr uint32_t FAULT=0x3F; // OTPW, OT, short to GND or supply
bool busOK=false;

void disableOutputs() {
  digitalWrite(EN,HIGH);
  digitalWrite(STEP,LOW);
}

#ifndef NATIVE_TEST
bool startBus() {
  // One-wire UART. RX sees our own bytes too. Never drive a high level
  // against a response from the TMC. No use of UART1's default flash pins.
  uart_config_t cfg={};
  cfg.baud_rate=19200;
  cfg.data_bits=UART_DATA_8_BITS;
  cfg.parity=UART_PARITY_DISABLE;
  cfg.stop_bits=UART_STOP_BITS_1;
  cfg.flow_ctrl=UART_HW_FLOWCTRL_DISABLE;
  cfg.source_clk=UART_SCLK_APB;
  if (uart_param_config(BUS,&cfg)!=ESP_OK ||
      uart_driver_install(BUS,512,0,0,nullptr,0)!=ESP_OK) return false;
  gpio_config_t pin={};
  pin.pin_bit_mask=1ULL<<PDN;
  pin.mode=GPIO_MODE_INPUT_OUTPUT_OD;
  pin.pull_up_en=GPIO_PULLUP_ENABLE;
  if (gpio_set_level(PDN,1)!=ESP_OK || gpio_config(&pin)!=ESP_OK) return false;
  gpio_matrix_out(PDN,U1TXD_OUT_IDX,false,false);
  gpio_matrix_in(PDN,U1RXD_IN_IDX,false);
  return true;
}

bool sendFrame(uint8_t *buf, int n) {
  buf[n-1]=crc(buf,n-1);
  if (uart_flush_input(BUS)!=ESP_OK ||
      uart_write_bytes(BUS,buf,n)!=n ||
      uart_wait_tx_done(BUS,pdMS_TO_TICKS(20))!=ESP_OK) return false;
  delayMicroseconds(700);
  return true;
}

#endif
bool readReg(uint8_t id,uint8_t reg,uint32_t &v) {
  uint8_t req[]={5,id,reg,0}, rx[12];
  if (!sendFrame(req,4)) return false;
  // Four echo bytes followed by eight reply bytes.
  int n=uart_read_bytes(BUS,rx,sizeof(rx),pdMS_TO_TICKS(25));
  return n==12 && !memcmp(rx,req,4) && response(rx+4,reg,v);
}

bool writeReg(uint8_t id,uint8_t reg,uint32_t v) {
  uint8_t frame[]={5,id,uint8_t(reg|128),uint8_t(v>>24),uint8_t(v>>16),uint8_t(v>>8),uint8_t(v),0};
  uint32_t a,b;
  return readReg(id,IFCNT,a) && sendFrame(frame,8) && readReg(id,IFCNT,b)
      && uint8_t(b-a)==1;
}

bool inspect() {
  disableOutputs();
  if (!busOK) return false;
  bool ok=true;
  for (uint8_t id : {1,3,0,2}) {
    uint32_t io=0, status=0, counter=0;
    bool found=readReg(id,IOIN,io) && readReg(id,DRV_STATUS,status) && readReg(id,IFCNT,counter);
    bool safe=found && (io>>24)==0x21 && ((io>>2)&3)==id && (io&1) && !(status&FAULT);
    Serial.printf("%s addr=%u %s IOIN=%08lx DRV=%08lx IFCNT=%lu\n",
      id==2?"E0":id==1?"X":id==3?"Y":"Z",id,!found?"SEM UART":safe?"OK":"BLOQUEADO",
      (unsigned long)io,(unsigned long)status,(unsigned long)counter);
    ok &= safe;
  }
  return ok;
}

bool configure(bool spread) {
  // Shared active-low enable. Electrically disable X/Y/Z before lowering it.
  for (uint8_t id : {1,3,0}) {
    uint32_t chop;
    if (!readReg(id,CHOP,chop) || !writeReg(id,CHOP,chop&~15u) ||
        !readReg(id,CHOP,chop) || (chop&15)) return false;
  }
  // Internal reference, external R110. Low sense, IRUN code 2 (~92 mA RMS
  // nominal after quantization), IHOLD code 0. No interpolation or double edge.
  const uint32_t g=(1u<<6)|(1u<<7)|(spread?4u:0u);
  uint32_t chop,pwm,v;
  if (!readReg(E0,CHOP,chop) || !readReg(E0,PWM,pwm)) return false;
  chop=(chop & ~((63u<<24)|(3u<<15)|15u)) | (4u<<24)|(1u<<17)|(1u<<15)|5u;
  pwm|=1u<<18;
  return writeReg(E0,GCONF,g) && writeReg(E0,CURRENT,(4u<<16)|(2u<<8))
      && writeReg(E0,0x13,0) && writeReg(E0,0x22,0) // TPWMTHRS, VACTUAL
      && writeReg(E0,PWM,pwm) && writeReg(E0,CHOP,chop)
      && writeReg(E0,GSTAT,7) && readReg(E0,GCONF,v) && v==g
      && readReg(E0,CHOP,v) && v==chop && readReg(E0,PWM,v) && v==pwm
      && readReg(E0,GSTAT,v) && !(v&7) && readReg(E0,DRV_STATUS,v) && !(v&FAULT);
}

void moveOnce(const Burst &b) {
  if (!inspect() || !configure(b.spread)) {
    Serial.println("BLOQUEADO: confira UART, alimentacao, jumper e drivers."); return;
  }
  uint32_t before,after,drv;
  if (!readReg(E0,MSCNT,before) || Serial.available()) {
    Serial.println("Cancelado antes de habilitar."); return;
  }
  digitalWrite(DIR,b.count>0?HIGH:LOW);
  int sent=0;
  unsigned half=500000/b.hz;
  uint32_t start=millis();
  digitalWrite(EN,LOW);
  delay(8);
  while (sent<abs(b.count) && millis()-start<1350 && !Serial.available()) {
    digitalWrite(STEP,HIGH);
    delayMicroseconds(half);
    digitalWrite(STEP,LOW);
    delayMicroseconds(half);
    ++sent;
    if (half>=500 || !(sent%32)) yield();
  }
  disableOutputs();
  Serial.printf("E0 %s %d/%d pulsos, %u Hz alvo, %lu ms. Saidas OFF.\n",
    sent==abs(b.count)?"FIM":"INTERROMPIDO",sent,abs(b.count),b.hz,(unsigned long)(millis()-start));
  if (!readReg(E0,MSCNT,after) || !readReg(E0,DRV_STATUS,drv)) {
    Serial.println("Sem leitura final. Nao repetir automaticamente."); return;
  }
  bool match=phaseMatches(before,after,b.count>0?sent:-sent);
  Serial.printf("MSCNT %lu -> %lu %s DRV=%08lx %s\n",(unsigned long)before,
    (unsigned long)after,match?"compativel":"divergente",(unsigned long)drv,
    (drv&FAULT)?"FALHA":"");
  Serial.println("MSCNT indica sequenciador, nao giro fisico.");
}

void setup() {
  gpio_set_level(GPIO_NUM_25,1);
  pinMode(EN,OUTPUT);
  digitalWrite(EN,HIGH);
  for (int p : {27,33,14,STEP,DIR}) { pinMode(p,OUTPUT); digitalWrite(p,LOW); }
  Serial.begin(115200);
  busOK=startBus();
  Serial.println("E4 E0 v2 | OFF | STATUS | GO +10 | GO -10 250 QUIET | STOP");
}

// Only harmless queries and STOP accept terminal formatting. Never trim,
// case-fold or skip a malformed prefix on a movement command.
bool isControl(const char *line, size_t n, const char *word) {
  if (n>=3 && !memcmp(line,"\xEF\xBB\xBF",3)) { line+=3; n-=3; }
  while (n && (*line==' ' || *line=='\t')) { ++line; --n; }
  while (n && (line[n-1]==' ' || line[n-1]=='\t')) --n;
  if (n!=strlen(word)) return false;
  for (size_t i=0; i<n; ++i) {
    char c=line[i];
    if (c>='a' && c<='z') c-=32;
    if (c!=word[i]) return false;
  }
  return true;
}

void loop() {
  static char line[40];
  static size_t n=0;
  static bool overflow=false, cr=false;
  if (!Serial.available()) { delay(1); return; }
  int ch=Serial.read();
  if (ch<0) return;
  if (ch!='\n' && ch!='\r') {
    if (cr || n>=sizeof(line)-1) overflow=true;
    else line[n++]=char(ch);
    return;
  }
  if (!n && !overflow) return;
  bool status=!overflow && isControl(line,n,"STATUS");
  bool stop=!overflow && isControl(line,n,"STOP");
  if (ch=='\r' && !status && !stop) {
    if (cr) overflow=true;
    cr=true;
    return;
  }
  disableOutputs();
  line[n]=0;
  Burst b{};
  if (status) Serial.println(inspect()?"UART OK / OFF":"BLOQUEADO / OFF");
  else if (stop) Serial.println("OFF");
  else if (!overflow && !memchr(line,0,n) && parse(line,b)) {
    moveOnce(b);
    disableOutputs();
    // Discard queued commands, including partial input following a stop.
    delay(30);
    while (Serial.available()) Serial.read();
  } else {
    Serial.printf("RX invalido%s | HEX",overflow?" (linha longa ou CR interno)":"");
    for (size_t i=0;i<n;i++) Serial.printf(" %02X",unsigned(uint8_t(line[i])));
    Serial.println(" | OFF. Envie STATUS");
  }
  n=0; overflow=false; cr=false;
}
