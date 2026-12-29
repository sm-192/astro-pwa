// Native fixture. Build with g++ -std=c++17 test/bench.cpp -o /tmp/e4-test
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <string>
#include "../src/diagnostic.h"

using std::string;
static unsigned nowUs, pulses, stopAt, writes, queries, successes, rejects;
static int pins[40];
static uint32_t regs[4][128];
static bool corrupt, missingAck;
static bool emptyAxesOffline;
static unsigned focusChecks;
static string input;
struct {
  bool available() {return !input.empty();}
  int read() {int c=input.front();input.erase(0,1);return c;}
  void println(const char *s) {
    if (!strcmp(s,"UART OK / OFF")) ++successes;
    if (!strcmp(s,"E0 OK / OFF")) ++focusChecks;
    if (strstr(s,"Envie STATUS")) ++rejects;
  }
  void begin(int) {}
  void printf(const char*,...) {}
} Serial;
enum { HIGH=1, LOW=0, INPUT=1, OUTPUT=3 };
int digitalRead(int p){return pins[p];}
void pinMode(int,int) {}
int gpio_set_level(int p,int v) {pins[p]=v;return 0;}
constexpr int GPIO_NUM_25=25;
void digitalWrite(int p,int v) {
  if (p==25 && v==0) {
    if (!emptyAxesOffline)
      for (int id:{0,1,3}) assert(!(regs[id][0x6c]&15));
    assert(regs[2][0x10]==0x40200 && (regs[2][0x6c]&15)==5);
  }
  if (p==16 && v) {
    assert(pins[25]==0);
    regs[2][0x6a]=(regs[2][0x6a]+(pins[17]?-16:16))&1023;
    if (++pulses==stopAt) input="STOP\nGO +10\n";
  }
  if (p==14||p==27||p==33) assert(v==0);
  pins[p]=v;
}
void delay(unsigned n){nowUs+=n*1000;}
void delayMicroseconds(unsigned n){nowUs+=n;}
uint32_t millis(){return nowUs/1000;}
void yield(){}
bool startBus(){return true;}
static bool localRoute=true,rxRoute=true,echoOK=true,monitorTX=true;
bool selectLocal(){monitorTX=true;return localRoute;}
bool selectRX(){monitorTX=false;return rxRoute;}
uint8_t frame[12];
static unsigned lastReply;
static bool replyPending=false;
bool sendFrame(uint8_t *b,int n){
  // A reply can still drive PDN for four bit times at 19200 baud.
  if (replyPending) assert(nowUs-lastReply >= 209);
  replyPending=false;
  b[n-1]=crc(b,n-1);
  auto id=b[1], reg=uint8_t(b[2]&127);
  assert(id<4);
  auto &v=regs[id][reg];
  if(n==8) {
    ++writes;
    if(!missingAck)regs[id][2]=(regs[id][2]+1)&255;
    v=reg==1 ? 0 : (uint32_t(b[3])<<24)|(b[4]<<16)|(b[5]<<8)|b[6];
  } else {
    if (!monitorTX) ++queries;
    memcpy(frame,b,4);
    frame[4]=5;frame[5]=255;frame[6]=reg;
    for(int i=0;i<4;i++) frame[7+i]=v>>(24-i*8);
    frame[11]=crc(frame+4,7)^corrupt;
  }
  return true;
}
static int rxSize=12;
static unsigned dropY=0;
static bool dropAck=false;
int uart_read_bytes(int,uint8_t *b,int n,int){
  if(n==4) {assert(monitorTX);if(!echoOK)return 0;memcpy(b,frame,4);return 4;}
  assert(!monitorTX);
  assert(n==12);
  if (emptyAxesOffline && frame[1]!=2) return 0;
  if (dropAck && writes && frame[1]==2 && frame[2]==2) {
    dropAck=false;
    return 0;
  }
  if (dropY && frame[1]==3 && frame[2]==0x6f) {
    --dropY;
    memcpy(b,frame,3);
    return 3;
  }
  if (rxSize==12 || rxSize==8) {
    lastReply=nowUs;
    replyPending=true;
  }
  if(rxSize>0) memcpy(b,frame+(rxSize==8?4:0),rxSize);
  return rxSize;
}
constexpr int BUS=1;
#define pdMS_TO_TICKS(x) (x)
#define NATIVE_TEST
#include "../src/main.cpp"
void command(string s){
  input=s+"\n";
  while(Serial.available()) loop();
  assert(pins[25] && !pins[16]);
}
int main(){
  const uint8_t probe[]={5,0,0};
  assert(crc(probe,3)==0x48);
  for(int id=0;id<4;id++) {
    regs[id][6]=0x21000001|(id<<2);
    regs[id][0x6c]=0x10000053;
    regs[id][2]=255;
  }
  setup();
  command("STATUS");
  command("GO +1");
  assert(!externalRX && !successes && !pulses && !writes && queries==0);
  for (bool *fault : {&localRoute,&rxRoute,&echoOK}) {
    *fault=false;
    command("STATUS RX");
    command("GO +1");
    assert(!externalRX && !successes && !pulses && !writes && !queries);
    *fault=true;
  }
  queries=0;
  command("STATUS RX");
  assert(externalRX && successes==1 && !writes && !pulses);
  for (auto query:{"STATUS","STATUS\r","\xEF\xBB\xBF" "STATUS\r"," \tStatus  ","status"}) {
    unsigned before=successes;
    command(query);
    assert(successes==before+1 && queries==successes*12 && !rejects);
  }
  input="STATUS\r";
  while (Serial.available()) loop();
  assert(successes==7 && !rejects);
  rxSize=8;
  command("STATUS");
  assert(successes==8);
  for (int len:{-1,0,2,3,4,7,9,11}) {
    rxSize=len;
    command("STATUS");
    command("GO +1");
    assert(successes==8 && !pulses && !writes);
  }
  rxSize=12;
  corrupt=true;command("STATUS");corrupt=false;
  assert(successes==8 && !pulses && !writes);
  unsigned before=queries;
  dropY=1;
  command("STATUS RX");
  assert(!dropY && successes==9 && queries==before+13 && !pulses && !writes);
  dropY=2;
  command("GO +1");
  assert(!dropY && !pulses && !writes);
  // An invalid read after a write must not cause another write.
  unsigned saved=regs[2][2];
  dropAck=true;
  assert(writeReg(2,0x10,0) && !dropAck && writes==1 && regs[2][2]==((saved+1)&255));
  writes=0;
  command("\r");
  command("");
  assert(!rejects);
  command("STATUS\\r\\n");
  command("\xEF\xBB\xBF" "GO +1");
  command(" GO +1");
  command("GO +1\r0");
  command(string("GO +1\0x",7));
  assert(rejects==5 && !pulses && !writes);
  for(auto line:{"GO","GO +0","GO -301","GO +2 20000","GO +4 BAD","go +3","GO +10 250 QUIET more","GO +99999999999999999999999999999999999999999999999","STOP"})command(line);
  assert(!writes && !pulses);
  corrupt=true;command("GO +1");corrupt=false;
  regs[2][0x6f]=1;command("GO +1");regs[2][0x6f]=0;
  regs[1][6]^=1;command("GO +1");regs[1][6]^=1;
  assert(!writes && !pulses);
  missingAck=true;command("GO +1");missingAck=false;
  assert(!pulses);
  command("GO +10\r");assert(pulses==10 && regs[2][0x6a]==864);
  command("GO -10 1000 SPREAD");assert(pulses==20 && regs[2][0x6a]==0 && (regs[2][0]&4));
  command("GO +300 6250 QUIET");assert(pulses==320 && !(regs[2][0]&4));
  stopAt=323;command("GO -300");assert(pulses==323);
  for(int id:{0,1,3}) regs[id][0x6c]=0x10000053;
  emptyAxesOffline=true;
  before=queries;
  unsigned w=writes;
  command("STATUS E0\r");
  assert(focusChecks==1 && queries==before+3 && writes==w && pulses==323);
  for(auto line:{"GO E0","GO E0 +301","GO E0 +0","GO E0  +1","GO E0 +1 BAD","GO +1"})
    command(line);
  corrupt=true;command("GO E0 +1");corrupt=false;
  regs[2][0x6f]=1;command("GO E0 +1");regs[2][0x6f]=0;
  assert(writes==w && pulses==323);
  missingAck=true;command("GO E0 +1");missingAck=false;
  assert(pulses==323);
  regs[2][0x6a]=8;
  command("GO E0 +1\r");assert(pulses==324 && regs[2][0x6a]==1016);
  command("GO +1");assert(pulses==324);
  emptyAxesOffline=false;
  command("GO E0 -1");assert(pulses==325 && regs[2][0x6a]==8);
  assert(phaseMatches(8,1016,1) && phaseMatches(1016,8,-1));
  assert(!phaseMatches(8,24,1) && !phaseMatches(8,8,1));
  assert(phaseMatches(8,8,64) && phaseMatches(8,872,10));
  auto turn=[](std::initializer_list<int> states){
    if (!settled) {delay(45);loop();}
    for(int ab:states){ pins[34]=ab>>1; pins[35]=ab&1; loop(); }
    assert(bool(pins[25])==!holding && !pins[16]);
  };
  w=writes;
  command("ENC TEST\r");turn({1,3,2,0});
  assert(dial==Dial::Test && pulses==325 && writes==w);
  command("STOP");
  externalRX=false;command("ENC E0");assert(dial==Dial::Off);
  command("STATUS E0");command("ENC E0\r");
  w=writes;
  turn({1,0,1,0,3,0});assert(pulses==325);
  turn({1,3,2,0});assert(pulses==335 && pins[17]);
  turn({2,3,1,0});assert(pulses==345 && !pins[17]);
  turn({1,3,2,0});turn({1,3,2,0});turn({1,3,2,0});
  assert(dial==Dial::Focus && pulses==415 && writes==w && holding);
  delay(60);turn({1,3,2,0});assert(pulses==425);
  delay(260);loop();assert(holding && phaseDelta==0);
  delay(250);loop();assert(!holding && pins[25] && dial==Dial::Focus);
  turn({1,3,2,0});assert(pulses==435 && writes==w && holding);
  command("STOP");assert(!holding && dial==Dial::Off);
  command("ENC E0");delay(30000);turn({1,3,2,0});
  assert(dial==Dial::Off && pulses==435);
  command("ENC E0");corrupt=true;turn({1,3,2,0});corrupt=false;
  assert(dial==Dial::Off && pulses==435);
  command("ENC E0");turn({1,3,2,0});regs[2][0x6a]^=16;
  delay(260);loop();assert(!holding && dial==Dial::Off && pins[25]);
  command("ENC E0");stopAt=447;turn({1,3,2,0});
  while (Serial.available()) loop();
  assert(dial==Dial::Off && pulses==447);
  command("ENC E0");w=writes;
  unsigned start=millis();
  for (int i=0;i<150;i++) {
    delay(210);
    turn({1,3,2,0});
  }
  assert(millis()-start>30000 && pulses==1947 && holding && writes==w);
  regs[2][0x6f]=1;delay(260);loop();
  assert(dial==Dial::Off && pins[25] && !holding && pulses==1947);
  puts("PASS boot, no auto motion, CRC, status, faults, IFCNT, interlock, modes, direction, stop, no queue");
}
