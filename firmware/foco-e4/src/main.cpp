// FYSETC E4 V1.0 bench. OnStep wiki 32747: JP3 (GPIO15 side) -> M-TX.
// Optional bench return M-RX -> GPIO21 is NOT part of OnStep wiring.
// No Bluetooth, WiFi, OnStep, EEPROM writes, automatic motion or homing.
#ifndef NATIVE_TEST
#include <Arduino.h>
#include <driver/uart.h>
#include <driver/gpio.h>
#include <soc/gpio_sig_map.h>
#include <soc/gpio_struct.h>
#include <rom/gpio.h>
#endif
#include "diagnostic.h"

constexpr int EN=25, STEP=16, DIR=17;
#ifndef NATIVE_TEST
constexpr gpio_num_t TX_PIN=GPIO_NUM_15, RX_PIN=GPIO_NUM_21;
constexpr uart_port_t BUS=UART_NUM_1;
#endif
constexpr uint8_t E0=2;
constexpr unsigned DRIVER_BAUD=19200;
// Allow 4 bit times for TX release plus margin for bus idle/recovery.
constexpr unsigned RX_GAP_US=(24u*1000000u+DRIVER_BAUD-1)/DRIVER_BAUD;
constexpr uint8_t GCONF=0, GSTAT=1, IFCNT=2, IOIN=6, CURRENT=0x10,
                  MSCNT=0x6A, CHOP=0x6C, DRV_STATUS=0x6F, PWM=0x70;
constexpr uint32_t FAULT=0x3F; // OTPW, OT, short to GND or supply
bool busOK=false;
bool externalRX=false;

void disableOutputs() {
  digitalWrite(EN,HIGH);
  digitalWrite(STEP,LOW);
}

#ifndef NATIVE_TEST
bool routed(gpio_num_t input) {
  return GPIO.func_out_sel_cfg[TX_PIN].func_sel==U1TXD_OUT_IDX &&
         GPIO.func_in_sel_cfg[U1RXD_IN_IDX].sig_in_sel &&
         GPIO.func_in_sel_cfg[U1RXD_IN_IDX].func_sel==input;
}

bool selectLocal() {
  gpio_matrix_in(TX_PIN,U1RXD_IN_IDX,false);
  return routed(TX_PIN);
}

bool startBus() {
  // Monitor only our own TX pad at first. Do not touch SDA/SCL at boot.
  uart_config_t cfg={};
  cfg.baud_rate=DRIVER_BAUD;
  cfg.data_bits=UART_DATA_8_BITS;
  cfg.parity=UART_PARITY_DISABLE;
  cfg.stop_bits=UART_STOP_BITS_1;
  cfg.flow_ctrl=UART_HW_FLOWCTRL_DISABLE;
  cfg.source_clk=UART_SCLK_APB;
  if (uart_param_config(BUS,&cfg)!=ESP_OK ||
      uart_driver_install(BUS,512,0,0,nullptr,0)!=ESP_OK) return false;
  // ESP-IDF 4.4.7 gpio_output_enable selects SIG_GPIO_OUT_IDX.
  // Set direction first, then attach UART1 last and verify its actual route.
  if (gpio_set_level(TX_PIN,1)!=ESP_OK ||
      gpio_set_direction(TX_PIN,GPIO_MODE_INPUT_OUTPUT)!=ESP_OK ||
      uart_set_pin(BUS,TX_PIN,UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE)!=ESP_OK ||
      uart_set_rx_full_threshold(BUS,1)!=ESP_OK ||
      uart_set_rx_timeout(BUS,2)!=ESP_OK) return false;
  return selectLocal();
}

bool selectRX() {
  return uart_set_pin(BUS,UART_PIN_NO_CHANGE,RX_PIN,UART_PIN_NO_CHANGE,UART_PIN_NO_CHANGE)==ESP_OK
      && routed(RX_PIN);
}

bool sendFrame(uint8_t *buf, int n) {
  if (!routed(externalRX?RX_PIN:TX_PIN)) return false;
  buf[n-1]=crc(buf,n-1);
  if (uart_flush_input(BUS)!=ESP_OK ||
      uart_write_bytes(BUS,buf,n)!=n ||
      uart_wait_tx_done(BUS,pdMS_TO_TICKS(20))!=ESP_OK) return false;
  delayMicroseconds(700);
  return true;
}

#endif
bool readAttempt(uint8_t id,uint8_t reg,uint32_t &v,bool &retryable) {
  retryable=false;
  uint8_t req[]={5,id,reg,0}, rx[12]={};
  if (!sendFrame(req,4)) {
    Serial.printf("addr=%u reg=%02X FALHA TX\n",id,reg);
    return false;
  }
  int n=uart_read_bytes(BUS,rx,sizeof(rx),pdMS_TO_TICKS(30));
  // A full buffer returns immediately, while the TMC may still drive PDN.
  delayMicroseconds(RX_GAP_US);
  bool echo=n>=4 && !memcmp(rx,req,4);
  int skip=echo?4:0;
  bool valid=n==skip+8 && response(rx+skip,reg,v);
  if (!valid) {
    retryable=n>=0;
    Serial.printf("addr=%u reg=%02X TX",id,reg);
    for (auto b:req) Serial.printf(" %02X",unsigned(b));
    Serial.printf(" RX(%d)",n);
    for (int i=0;i<n;i++) Serial.printf(" %02X",unsigned(rx[i]));
    const char *reason=n<0?"ERRO RX":n==0?"SEM RX":
      echo && n==4?"SO ECO":n!=skip+8?"QUADRO INCOMPLETO OU RUIDO":
      rx[skip]!=5 || rx[skip+1]!=255 || rx[skip+2]!=reg?"CABECALHO INVALIDO":"CRC INVALIDO";
    Serial.printf(" | %s\n",reason);
  }
  return valid;
}

bool readReg(uint8_t id,uint8_t reg,uint32_t &v) {
  bool retryable;
  if (readAttempt(id,reg,v,retryable)) return true;
  if (!retryable) return false;
  // Retry only an unanswered or malformed read. Never resend writes or pulses.
  delay(15);
  bool ok=readAttempt(id,reg,v,retryable);
  Serial.printf("addr=%u reg=%02X RELEITURA %s\n",id,reg,ok?"OK":"FALHOU");
  return ok;
}

bool writeReg(uint8_t id,uint8_t reg,uint32_t v) {
  uint8_t frame[]={5,id,uint8_t(reg|128),uint8_t(v>>24),uint8_t(v>>16),uint8_t(v>>8),uint8_t(v),0};
  uint32_t a,b;
  return readReg(id,IFCNT,a) && sendFrame(frame,8) && readReg(id,IFCNT,b)
      && uint8_t(b-a)==1;
}

bool localEcho() {
  uint8_t req[]={5,E0,IOIN,0}, echo[4]={};
  if (!selectLocal() || !sendFrame(req,4)) {
    Serial.println("TX15 FALHA ROTA OU TX");
    return false;
  }
  int n=uart_read_bytes(BUS,echo,4,pdMS_TO_TICKS(25));
  bool ok=n==4 && !memcmp(req,echo,4);
  Serial.printf("TX15 %s RX(%d)",ok?"ECO LOCAL OK":"FALHA ECO LOCAL",n);
  for (int i=0;i<n;i++) Serial.printf(" %02X",unsigned(echo[i]));
  Serial.println("");
  // Let the TMC reply to the IOIN probe before switching the input.
  delay(15);
  return ok;
}

bool inspect(bool trace,bool e0Only) {
  disableOutputs();
  if (!busOK) { Serial.println("UART1 nao inicializada"); return false; }
  if (!externalRX) {
    Serial.println("OnStepX TX15 sem retorno RX. Drivers nao verificados.");
    return false;
  }
  if (trace) {
#ifndef NATIVE_TEST
    delay(5);
    Serial.printf("E4 v10 | UART1 %u | TX15 RX21 | RX repouso=%d | pausa=%u us | OFF\n",
                  DRIVER_BAUD,gpio_get_level(RX_PIN),RX_GAP_US);
#endif
  }
  bool ok=true;
  for (uint8_t id : {1,3,0,2}) {
    if (e0Only && id!=E0) continue;
    uint32_t io=0, status=0, counter=0;
    const char *axis=id==2?"E0":id==1?"X":id==3?"Y":"Z";
    if (!readReg(id,IOIN,io) || !readReg(id,DRV_STATUS,status) || !readReg(id,IFCNT,counter)) {
      Serial.printf("%s addr=%u SEM LEITURA VALIDA\n",axis,id);
      ok=false;
      continue;
    }
    bool safe=(io>>24)==0x21 && ((io>>2)&3)==id && (io&1) && !(status&FAULT);
    Serial.printf("%s addr=%u %s IOIN=%08lx DRV=%08lx IFCNT=%lu\n",
      axis,id,safe?"OK":"BLOQUEADO",
      (unsigned long)io,(unsigned long)status,(unsigned long)counter);
    ok &= safe;
  }
  return ok;
}

bool configure(bool spread,bool e0Only) {
  // Shared EN. GO E0 requires physically empty X/Y/Z connectors.
  for (uint8_t id : {1,3,0}) {
    uint32_t chop;
    if (!readReg(id,CHOP,chop) || !writeReg(id,CHOP,chop&~15u) ||
        !readReg(id,CHOP,chop) || (chop&15)) {
      if (!e0Only) return false;
      Serial.printf("AVISO addr=%u OFF nao confirmado. X/Y/Z devem estar sem motores.\n",id);
    }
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

bool moveOnce(const Burst &b) {
  if (!inspect(false,b.e0Only) || !configure(b.spread,b.e0Only)) {
    Serial.println("BLOQUEADO: confira UART, alimentacao, jumper e drivers."); return false;
  }
  uint32_t before,after,drv;
  if (!readReg(E0,MSCNT,before) || Serial.available()) {
    Serial.println("Cancelado antes de habilitar."); return false;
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
    Serial.println("Sem leitura final. Nao repetir automaticamente."); return false;
  }
  bool match=phaseMatches(before,after,b.count>0?sent:-sent);
  Serial.printf("MSCNT %lu -> %lu %s DRV=%08lx %s\n",(unsigned long)before,
    (unsigned long)after,match?"compativel":"divergente",(unsigned long)drv,
    (drv&FAULT)?"FALHA":"");
  Serial.println("MSCNT indica sequenciador, nao giro fisico.");
  return match && !(drv&FAULT) && sent==abs(b.count);
}

constexpr int ENC_CLK=34, ENC_DT=35;
enum class Dial { Off, Test, Focus };
Dial dial=Dial::Off;
bool holding=false;
uint32_t phaseStart, checkedAt;
int phaseDelta=0, lastSign=0, dialSteps=10;
uint32_t dialStart, stableSince;
int previousAB, quarters;
bool settled;

int readAB() { return 2*digitalRead(ENC_CLK)+digitalRead(ENC_DT); }

void resetDial() {
  previousAB=readAB();
  quarters=0;
  stableSince=millis();
  settled=false;
}

void stopDial() {
  dial=Dial::Off;
  disableOutputs();
  holding=false;
  delay(30);
  while (Serial.available()) Serial.read();
  Serial.println("ENC OFF");
}

// Never buffer turns. Check actual sequencer progress between short bursts.
bool checkPhase() {
  uint32_t phase,drv,state;
  if (!readReg(E0,DRV_STATUS,drv) || (drv&FAULT) ||
      !readReg(E0,GSTAT,state) || (state&7) ||
      !readReg(E0,MSCNT,phase) || !phaseMatches(phaseStart,phase,phaseDelta)) {
    Serial.println("ENC falha UART, driver ou MSCNT");
    return false;
  }
  Serial.printf("MSCNT %lu -> %lu compativel | saldo %+d\n",
                (unsigned long)phaseStart,(unsigned long)phase,phaseDelta);
  phaseStart=phase;
  phaseDelta=0;
  checkedAt=millis();
  return true;
}

bool followDial(int sign) {
  uint32_t now=millis();
  if (!holding) {
    uint32_t state,drv;
    if (!readReg(E0,GSTAT,state) || (state&7) ||
        !readReg(E0,DRV_STATUS,drv) || (drv&FAULT) ||
        !readReg(E0,MSCNT,phaseStart) || Serial.available()) return false;
    digitalWrite(EN,LOW);
    holding=true;
    delay(8);
    checkedAt=millis();
    phaseDelta=0;
    lastSign=0;
  }
  // Nano timing, with gradual gain. A reversal always starts fine.
  if (sign!=lastSign || now-dialStart>=50) dialSteps=10;
  else if (dialSteps<40) dialSteps*=2;
  lastSign=sign;
  dialStart=now;
  digitalWrite(DIR,sign>0?HIGH:LOW);
  delayMicroseconds(5);
  for (int i=0;i<dialSteps;i++) {
    if (Serial.available()) return false;
    digitalWrite(STEP,HIGH);
    delayMicroseconds(80);
    digitalWrite(STEP,LOW);
    delayMicroseconds(80);
    phaseDelta+=sign;
  }
  Serial.printf("ENC %+d\n",sign*dialSteps);
  return true;
}

void pollDial() {
  if (dial==Dial::Off) return;
  uint32_t now=millis();
  if (now-dialStart>=30000) { stopDial(); return; }
  if (holding && (now-dialStart>=500 || now-checkedAt>=250)) {
    if (now-dialStart>=500) {
      disableOutputs();
      holding=false;
      Serial.println("E0 OFF | ENC ativo");
    }
    if (!checkPhase()) { stopDial(); return; }
    if (Serial.available()) return;
  }
  int ab=readAB();
  if (!settled) {
    if (ab!=previousAB) resetDial();
    else if (now-stableSince>=40) settled=true;
    return;
  }
  if (ab==previousAB) return;
  // Count full Gray-code cycles. Contact bounce reverses the partial count.
  static constexpr int8_t delta[]={0,1,-1,0, -1,0,0,1, 1,0,0,-1, 0,-1,1,0};
  int step=delta[4*previousAB+ab];
  if (!step) { resetDial(); return; }
  previousAB=ab;
  quarters+=step;
  if (abs(quarters)<4) return;
  int sign=quarters>0?1:-1;
  quarters=0;
  if (dial==Dial::Test) Serial.println(sign>0?"ENC +":"ENC -");
  else if (!followDial(sign)) stopDial();
}

void setup() {
  gpio_set_level(GPIO_NUM_25,1);
  pinMode(EN,OUTPUT);
  digitalWrite(EN,HIGH);
  for (int p : {27,33,14,STEP,DIR}) { pinMode(p,OUTPUT); digitalWrite(p,LOW); }
  Serial.begin(115200);
  busOK=startBus();
  Serial.println("E4 E0 v10 | OFF | STATUS | STATUS RX | STATUS E0 | ENC TEST | STOP");
  Serial.println("GO E0 somente com X/Y/Z fisicamente desconectados.");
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
  if (!Serial.available()) { pollDial(); delay(1); return; }
  if (dial!=Dial::Off) {
    stopDial();
    return;
  }
  int ch=Serial.read();
  if (ch<0) return;
  if (ch!='\n' && ch!='\r') {
    if (cr || n>=sizeof(line)-1) overflow=true;
    else line[n++]=char(ch);
    return;
  }
  if (!n && !overflow) return;
  bool focusStatus=!overflow && isControl(line,n,"STATUS E0");
  bool requestRX=focusStatus || (!overflow && isControl(line,n,"STATUS RX"));
  bool status=requestRX || (!overflow && isControl(line,n,"STATUS"));
  bool stop=!overflow && isControl(line,n,"STOP");
  bool testDial=!overflow && isControl(line,n,"ENC TEST");
  bool armDial=!overflow && n==6 && !memcmp(line,"ENC E0",6);
  if (ch=='\r' && !status && !stop) {
    if (cr) overflow=true;
    cr=true;
    return;
  }
  disableOutputs();
  line[n]=0;
  Burst b{};
  if (status) {
    bool wantRX=requestRX || externalRX;
    externalRX=false;
    bool local=busOK && localEcho();
    if (!busOK) Serial.println("FALHA UART1 / ROTA GPIO");
    if (local && wantRX) {
      externalRX=selectRX();
      if (!externalRX) Serial.println("FALHA ROTA RX21");
    }
    if (local && inspect(true,focusStatus))
      Serial.println(focusStatus?"E0 OK / OFF":"UART OK / OFF");
    else Serial.println("BLOQUEADO / OFF");
  }
  else if (stop) Serial.println("OFF");
  else if (testDial || armDial) {
    if (armDial && (!externalRX || !inspect(false,true) || !configure(false,true))) {
      Serial.println("ENC BLOQUEADO | STATUS E0");
    } else {
      pinMode(ENC_CLK,INPUT);
      pinMode(ENC_DT,INPUT);
      dial=testDial?Dial::Test:Dial::Focus;
      dialStart=millis();
      resetDial();
      Serial.println(testDial?"ENC TEST | OFF | 30 s":"ENC E0 LIVRE | 10/20/40 | 30 s inativo | STOP");
    }
  }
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
