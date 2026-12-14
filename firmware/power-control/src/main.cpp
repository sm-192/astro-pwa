
#include <Wire.h>
#include <avr/interrupt.h>
#include <util/atomic.h>

// ==========================================
// ASTROBERRY POWER CONTROL V0.4
// ATmega328P - 3.3V / 8MHz interno
// ==========================================

// PINAGEM
// PINAGEM ATUALIZADA
const uint8_t PIN_BATTERY   = A3;
const uint8_t PIN_GPS_RED   = 3;
const uint8_t PIN_GPS_GREEN = 2;
const uint8_t PIN_MOUNT_LED = 4;
const uint8_t PIN_POWER_LED = 5;
const uint8_t PIN_RELAY     = 6;
const uint8_t PIN_BUTTON    = 7;

// CONFIGURACOES
const uint8_t I2C_ADDRESS = 0x08;

const uint8_t RELAY_ON  = LOW;
const uint8_t RELAY_OFF = HIGH;

const uint8_t BUTTON_PRESSED = LOW;

// Ajuste visual do amarelo (0..255): reduza o verde se ainda ficar esverdeado.
// PWM de 32 niveis nos DOIS canais, inclusive D2 sem PWM por hardware.
const uint8_t GPS_2D_RED_LEVEL = 255;
const uint8_t GPS_2D_GREEN_LEVEL = 96;
const unsigned long GPS_2D_BLINK_MS = 500;

// Timer2 exclusivo dos LEDs GPS. Timer0/millis(), I2C e energia preservados.
// Tick ~16 kHz / 32 fases = ~500 Hz de PWM em F_CPU=8 MHz.
const uint8_t GPS_PWM_STEPS = 32;
const uint8_t GPS_PORT_MASK = _BV(PD2) | _BV(PD3);
static_assert(PIN_GPS_RED == 3 && PIN_GPS_GREEN == 2,
              "Revisar o PWM PORTD se mudar a pinagem GPS");
static_assert(F_CPU == 8000000UL, "PWM GPS configurado para 8 MHz");
volatile uint8_t gpsRedDuty = 0;
volatile uint8_t gpsGreenDuty = 0;
volatile uint8_t gpsPwmPhase = 0;

ISR(TIMER2_COMPA_vect) {
  const uint8_t phase = gpsPwmPhase;
  uint8_t output = 0;
  if (phase < gpsRedDuty) output |= _BV(PD3);
  if (phase < gpsGreenDuty) output |= _BV(PD2);
  PORTD = (PORTD & ~GPS_PORT_MASK) | output;
  gpsPwmPhase = (phase + 1) & (GPS_PWM_STEPS - 1);
}

void setGpsLevels(uint8_t red, uint8_t green) {
  const uint8_t redDuty = ((uint16_t)red * GPS_PWM_STEPS + 127) / 255;
  const uint8_t greenDuty = ((uint16_t)green * GPS_PWM_STEPS + 127) / 255;
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    gpsRedDuty = redDuty;
    gpsGreenDuty = greenDuty;
  }
}

void startGpsPwm() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    gpsRedDuty = 0;
    gpsGreenDuty = 0;
    gpsPwmPhase = 0;
    TCCR2A = _BV(WGM21);  // CTC, sem saidas OC2A/OC2B por hardware.
    TCCR2B = 0;
    TCNT2 = 0;
    OCR2A = (F_CPU / 8UL / 16000UL) - 1;
    TIFR2 = _BV(OCF2A);
    TIMSK2 = _BV(OCIE2A);
    TCCR2B = _BV(CS21);   // Prescaler8. Nao usar tone()/analogWrite emTimer2.
  }
}

void stopGpsPwm() {
  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    TIMSK2 &= ~_BV(OCIE2A);
    TCCR2B = 0;
    gpsRedDuty = 0;
    gpsGreenDuty = 0;
    PORTD &= ~GPS_PORT_MASK;
  }
}

const float ADC_REFERENCE = 3.3;
const float BAT_DIVIDER = 11.0;
const float BAT_CALIBRATION = 1.0;

const uint16_t BAT_LOW_MV = 9600;

const unsigned long BAT_INTERVAL = 1000;
const unsigned long BAT_LOW_TIME = 10000;
const unsigned long BUTTON_HOLD = 2000;
const unsigned long DEBOUNCE = 50;
const unsigned long CUT_DELAY = 30000;

// ESTADOS DO SISTEMA
enum PowerState {
  POWER_RUNNING = 0,
  POWER_SHUTDOWN_REQUESTED = 1,
  POWER_CUT_WAIT = 2
};

enum GPSState {
  GPS_NO_FIX = 0,
  GPS_FIX_2D = 1,
  GPS_FIX_3D = 2
};

enum MountState {
  MOUNT_IDLE = 0,
  MOUNT_TRACKING = 1,
  MOUNT_GOTO = 2
};

// VARIAVEIS
volatile uint8_t powerState = POWER_RUNNING;
volatile uint8_t gpsState = GPS_NO_FIX;
volatile uint8_t mountState = MOUNT_IDLE;

volatile uint16_t batteryMV = 0;

volatile bool shutdownRequest = false;
volatile bool cutAuthorized = false;

unsigned long lastBatteryRead = 0;
unsigned long lowBatterySince = 0;
unsigned long cutStarted = 0;

bool lowBatteryActive = false;

bool buttonArmed = false;
bool buttonStable = false;
bool buttonLastRaw = false;
bool buttonHandled = false;

unsigned long buttonChanged = 0;
unsigned long buttonPressedAt = 0;

char serialBuffer[24];
uint8_t serialIndex = 0;

// ==========================================
// LEITURA DA BATERIA
// ==========================================

uint16_t readBattery() {
  uint32_t sum = 0;

  analogRead(PIN_BATTERY);

  for (uint8_t i = 0; i < 32; i++) {
    sum += analogRead(PIN_BATTERY);
  }

  float adc = sum / 32.0;

  float voltage =
      (adc / 1023.0)
      * ADC_REFERENCE
      * BAT_DIVIDER
      * BAT_CALIBRATION;

  return (uint16_t)(voltage * 1000.0 + 0.5);
}

// ==========================================
// SOLICITAR SHUTDOWN
// ==========================================

void requestShutdown() {
  if (powerState != POWER_RUNNING) {
    return;
  }

  powerState = POWER_SHUTDOWN_REQUESTED;

  Serial.println(F("SHUTDOWN_REQUESTED"));
}

// ==========================================
// AUTORIZAR CORTE
// ==========================================

void authorizeCut() {
  if (powerState != POWER_SHUTDOWN_REQUESTED) {
    return;
  }

  cutStarted = millis();
  powerState = POWER_CUT_WAIT;

  Serial.println(F("POWER_CUT_AUTHORIZED"));
}

// ==========================================
// DESLIGAMENTO TOTAL
// ==========================================

void powerOff() {
  Serial.println(F("POWER_OFF"));
  Serial.flush();

  stopGpsPwm();  // O ISR nao pode reacender LEDs depois do corte.

  Wire.end();

  pinMode(A4, INPUT);
  pinMode(A5, INPUT);

  digitalWrite(A4, LOW);
  digitalWrite(A5, LOW);

  digitalWrite(PIN_POWER_LED, LOW);
  digitalWrite(PIN_GPS_RED, LOW);
  digitalWrite(PIN_GPS_GREEN, LOW);
  digitalWrite(PIN_MOUNT_LED, LOW);

  digitalWrite(PIN_RELAY, RELAY_OFF);

  // Impede novo acionamento caso o botao
  // ainda esteja pressionado.
  while (true) {
    delay(100);
  }
}

// ==========================================
// CONTROLE DO BOTAO
// ==========================================

void updateButton() {
  unsigned long now = millis();

  bool raw =
      digitalRead(PIN_BUTTON) == BUTTON_PRESSED;

  if (raw != buttonLastRaw) {
    buttonLastRaw = raw;
    buttonChanged = now;
  }

  if (now - buttonChanged < DEBOUNCE) {
    return;
  }

  if (raw != buttonStable) {
    buttonStable = raw;

    if (buttonStable) {
      buttonPressedAt = now;
      buttonHandled = false;
    }
  }

  // Ignora o pressionamento utilizado
  // para ligar o circuito.
  if (!buttonArmed) {
    if (!buttonStable) {
      buttonArmed = true;
    }
    return;
  }

  if (buttonStable && !buttonHandled) {
    if (now - buttonPressedAt >= BUTTON_HOLD) {
      buttonHandled = true;
      requestShutdown();
    }
  }
}

// ==========================================
// MONITORAMENTO DA BATERIA
// ==========================================

void updateBattery() {
  unsigned long now = millis();

  if (now - lastBatteryRead < BAT_INTERVAL) {
    return;
  }

  lastBatteryRead = now;

  uint16_t voltage = readBattery();

  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    batteryMV = voltage;
  }

  if (powerState != POWER_RUNNING) {
    return;
  }

  if (voltage < BAT_LOW_MV) {

    if (!lowBatteryActive) {
      lowBatteryActive = true;
      lowBatterySince = now;
    }

    if (now - lowBatterySince >= BAT_LOW_TIME) {
      Serial.println(F("LOW_BATTERY"));
      requestShutdown();
    }

  } else {
    lowBatteryActive = false;
  }
}

// ==========================================
// COMANDOS I2C
// ==========================================

void processCommand(uint8_t command) {
  switch (command) {

    case 0x01:
      shutdownRequest = true;
      break;

    case 0x02:
      cutAuthorized = true;
      break;

    case 0x10:
      gpsState = GPS_NO_FIX;
      break;

    case 0x11:
      gpsState = GPS_FIX_2D;
      break;

    case 0x12:
      gpsState = GPS_FIX_3D;
      break;

    case 0x20:
      mountState = MOUNT_IDLE;
      break;

    case 0x21:
      mountState = MOUNT_TRACKING;
      break;

    case 0x22:
      mountState = MOUNT_GOTO;
      break;
  }
}

void receiveEvent(int count) {
  while (Wire.available()) {
    processCommand(Wire.read());
  }
}

// ==========================================
// TELEMETRIA I2C - 5 BYTES
// ==========================================

void requestEvent() {
  uint16_t voltage = batteryMV;

  uint8_t data[5];

  data[0] = powerState;
  data[1] = voltage & 0xFF;
  data[2] = (voltage >> 8) & 0xFF;
  data[3] = gpsState;
  data[4] = mountState;

  Wire.write(data, sizeof(data));
}

// ==========================================
// CONTROLE DE ENERGIA
// ==========================================

void updatePower() {
  bool request;
  bool authorized;

  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    request = shutdownRequest;
    authorized = cutAuthorized;

    shutdownRequest = false;
    cutAuthorized = false;
  }

  if (request) {
    requestShutdown();
  }

  if (authorized) {
    authorizeCut();
  }

  if (powerState == POWER_CUT_WAIT) {
    if (millis() - cutStarted >= CUT_DELAY) {
      powerOff();
    }
  }
}

// ==========================================
// CONTROLE DOS LEDS
// ==========================================

void updateLEDs() {
  unsigned long now = millis();

  bool blinkSlow = (now / 500) % 2;
  bool blinkFast = (now / 250) % 2;

  // LED DO BOTAO
  if (powerState == POWER_RUNNING) {
    digitalWrite(PIN_POWER_LED, HIGH);
  } else {
    digitalWrite(PIN_POWER_LED, blinkFast);
  }

  // GPS
  switch (gpsState) {

    case GPS_NO_FIX:
      setGpsLevels(blinkSlow ? 255 : 0, 0);
      break;

    case GPS_FIX_2D:
      if ((now / GPS_2D_BLINK_MS) % 2) {
        setGpsLevels(GPS_2D_RED_LEVEL, GPS_2D_GREEN_LEVEL);
      } else {
        setGpsLevels(0, 0);
      }
      break;

    case GPS_FIX_3D:
      setGpsLevels(0, 255);
      break;
  }

  // MONTAGEM
  switch (mountState) {

    case MOUNT_IDLE:
      digitalWrite(PIN_MOUNT_LED, LOW);
      break;

    case MOUNT_TRACKING:
      digitalWrite(PIN_MOUNT_LED, HIGH);
      break;

    case MOUNT_GOTO:
      digitalWrite(PIN_MOUNT_LED, blinkFast);
      break;
  }
}

// ==========================================
// DIAGNOSTICO SERIAL
// ==========================================

void printStatus() {
  uint16_t voltage;

  ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
    voltage = batteryMV;
  }

  Serial.println(F("------------------------"));
  Serial.print(F("BATTERY: "));
  Serial.print(voltage / 1000.0, 3);
  Serial.println(F(" V"));

  Serial.print(F("POWER: "));
  Serial.println(powerState);

  Serial.print(F("GPS: "));
  Serial.println(gpsState);

  Serial.print(F("MOUNT: "));
  Serial.println(mountState);

  Serial.print(F("BUTTON: "));
  Serial.println(digitalRead(PIN_BUTTON));

  Serial.print(F("F_CPU: "));
  Serial.println(F_CPU);

  Serial.println(F("------------------------"));
}

void executeSerialCommand(const char* cmd) {

  if (!strcmp(cmd, "STATUS")) {
    printStatus();

  } else if (!strcmp(cmd, "SHUTDOWN")) {
    requestShutdown();

  } else if (!strcmp(cmd, "CUT")) {
    authorizeCut();

  } else if (!strcmp(cmd, "OFF")) {
    // Corte imediato - somente para bancada.
    powerOff();

  } else if (!strcmp(cmd, "GPS0")) {
    processCommand(0x10);

  } else if (!strcmp(cmd, "GPS2")) {
    processCommand(0x11);

  } else if (!strcmp(cmd, "GPS3")) {
    processCommand(0x12);

  } else if (!strcmp(cmd, "IDLE")) {
    processCommand(0x20);

  } else if (!strcmp(cmd, "TRACK")) {
    processCommand(0x21);

  } else if (!strcmp(cmd, "GOTO")) {
    processCommand(0x22);

  } else {
    Serial.println(F("UNKNOWN_COMMAND"));
  }
}

void updateSerial() {
  while (Serial.available()) {
    char c = Serial.read();

    if (c == '\r' || c == '\n') {

      if (serialIndex > 0) {
        serialBuffer[serialIndex] = '\0';
        executeSerialCommand(serialBuffer);
        serialIndex = 0;
      }

    } else if (serialIndex < sizeof(serialBuffer) - 1) {
      serialBuffer[serialIndex++] = c;
    }
  }
}

// ==========================================
// INICIALIZACAO
// ==========================================

void setup() {

  // Assume o selo de contato imediatamente.
  digitalWrite(PIN_RELAY, RELAY_OFF);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, RELAY_ON);

  pinMode(PIN_BUTTON, INPUT_PULLUP);

  pinMode(PIN_POWER_LED, OUTPUT);
  pinMode(PIN_GPS_RED, OUTPUT);
  pinMode(PIN_GPS_GREEN, OUTPUT);
  pinMode(PIN_MOUNT_LED, OUTPUT);

  digitalWrite(PIN_POWER_LED, LOW);
  digitalWrite(PIN_GPS_RED, LOW);
  digitalWrite(PIN_GPS_GREEN, LOW);
  digitalWrite(PIN_MOUNT_LED, LOW);

  analogReference(DEFAULT);

  startGpsPwm();

  Serial.begin(9600);

  buttonStable =
      digitalRead(PIN_BUTTON) == BUTTON_PRESSED;

  buttonLastRaw = buttonStable;
  buttonChanged = millis();

  // Aguarda estabilizacao do rele.
  delay(150);

  batteryMV = readBattery();

  Wire.begin(I2C_ADDRESS);

  // Desativa pull-ups internos do I2C.
  // Utiliza os pull-ups do Raspberry Pi.
  digitalWrite(A4, LOW);
  digitalWrite(A5, LOW);

  Wire.onReceive(receiveEvent);
  Wire.onRequest(requestEvent);

  digitalWrite(PIN_POWER_LED, HIGH);

  Serial.println(F("ASTROBERRY POWER V0.4"));
  Serial.println(F("SYSTEM_READY"));

  printStatus();
}

// ==========================================
// LOOP PRINCIPAL
// ==========================================

void loop() {
  updateSerial();
  updateButton();
  updateBattery();
  updatePower();
  updateLEDs();
}
