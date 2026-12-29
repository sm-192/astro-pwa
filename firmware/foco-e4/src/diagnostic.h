#pragma once
#include <stdint.h>
#include <string.h>

// TMC2209 UART, LSB first within each byte.
inline uint8_t crc(const uint8_t *data, int length) {
  uint8_t v = 0;
  while (length--) {
    uint8_t b = *data++;
    for (int bit=0; bit<8; ++bit, b>>=1)
      v = (v<<1) ^ (((v>>7) ^ (b&1)) ? 7 : 0);
  }
  return v;
}

inline bool response(const uint8_t *p, uint8_t reg, uint32_t &value) {
  if (p[0]!=5 || p[1]!=255 || p[2]!=reg || crc(p,7)!=p[7]) return false;
  value = (uint32_t(p[3])<<24) | (uint32_t(p[4])<<16) | (uint32_t(p[5])<<8) | p[6];
  return true;
}

// A whole line commands one finite burst. No persistent direction or speed.
struct Burst { int count; unsigned hz; bool spread; bool e0Only; };
inline bool parse(const char *p, Burst &out) {
  if (strncmp(p,"GO ",3)) return false;
  p+=3;
  bool e0Only=!strncmp(p,"E0 ",3);
  if (e0Only) p+=3;
  if (*p!='+' && *p!='-') return false;
  int sign = (*p++=='+') ? 1 : -1;
  int n=0;
  if (*p=='0') return false;
  while (*p>='0' && *p<='9') {
    n=n*10+(*p++-'0');
    if (n>300) return false;
  }
  if (!n) return false;
  unsigned hz=250;
  if (*p) {
    if (*p++!=' ') return false;
    hz=0;
    while (*p>='0' && *p<='9') {
      hz=hz*10+(*p++-'0');
      if (hz>6250) return false;
    }
    if (hz!=250 && hz!=1000 && hz!=6250) return false;
  }
  if (*p && strcmp(p," SPREAD") && strcmp(p," QUIET")) return false;
  out={sign*n,hz,!strcmp(p," SPREAD"),e0Only};
  return true;
}
inline bool phaseMatches(unsigned before, unsigned after, int count) {
  // GCONF.shaft=0. Positive commands set DIR high, decreasing MSCNT.
  return ((after-before)&1023u)==((-16*count)&1023u);
}
