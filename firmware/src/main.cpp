// SPI probe for the SX1262 on the Seeed Wio-SX1262 (XIAO ESP32-S3 kit).
// Text commands, one per line. It sends nothing to the radio on its own, except what "R" does.
#include <Arduino.h>
#include <SPI.h>
#include <driver/gpio.h>
#include <esp_rom_gpio.h>
#include <soc/gpio_sig_map.h>

static const int SCK_ = 7, MISO_ = 8, MOSI_ = 9;
static int CS_ = 41, RST_ = 42, BUSY_ = 40, DIO1_ = 39, RXEN_ = 38;  // board-to-board connector; "m" changes them
static uint32_t hz = 8000000;
static uint8_t cap[131072];

static bool ready(uint32_t us = 20000) {
  uint32_t t = micros();
  while (digitalRead(BUSY_)) if (micros() - t > us) return false;
  return true;
}
// full duplex transfer in place; false when BUSY stays high before the transfer
static bool xfer(uint8_t *b, size_t n) {
  if (!ready()) return false;
  digitalWrite(CS_, LOW); SPI.transferBytes(b, b, n); digitalWrite(CS_, HIGH);
  delayMicroseconds(1);  // BUSY rises at most 600 ns after NSS
  return true;
}
static bool rdreg(uint16_t a, uint8_t *o, size_t n) {
  static uint8_t b[260];
  memset(b, 0, n + 4); b[0] = 0x1D; b[1] = a >> 8; b[2] = a;
  if (!xfer(b, n + 4)) return false;
  memcpy(o, b + 4, n); return true;
}
static void hex(const uint8_t *b, size_t n) { for (size_t i = 0; i < n; i++) Serial.printf("%02x", b[i]); }

static void run(char *l) {
  char *sv, *c = strtok_r(l, " ", &sv); if (!c) return;
  uint32_t v[4] = {0}; char *h = nullptr; int n = 0;
  for (char *t; n < 4 && (t = strtok_r(nullptr, " ", &sv)); n++) { if (!n) h = t; v[n] = strtoul(t, nullptr, 0); }
  if (!strcmp(c, "p")) Serial.printf("OK sx1262-probe busy=%d dio1=%d\n", digitalRead(BUSY_), digitalRead(DIO1_));
  else if (!strcmp(c, "R")) {                        // hardware reset, nothing else
    digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); delay(10);
    Serial.println(ready(100000) ? "OK" : "ERR busy");
  } else if (!strcmp(c, "f")) {                      // SPI clock
    SPI.endTransaction(); hz = constrain(v[0], 100000u, 16000000u);
    SPI.beginTransaction(SPISettings(hz, MSBFIRST, SPI_MODE0)); Serial.printf("OK %u\n", hz);
  } else if (!strcmp(c, "m") && n == 4) {            // pins: CS RST BUSY DIO1
    pinMode(CS_, INPUT); pinMode(RST_, INPUT); CS_ = v[0]; RST_ = v[1]; BUSY_ = v[2]; DIO1_ = v[3];
    pinMode(CS_, OUTPUT); digitalWrite(CS_, HIGH); pinMode(RST_, OUTPUT); digitalWrite(RST_, HIGH);
    pinMode(BUSY_, INPUT); pinMode(DIO1_, INPUT); Serial.println("OK");
  } else if (!strcmp(c, "g")) {                      // level of one input with pull-down, then with pull-up
    pinMode(v[0], INPUT_PULLDOWN); delay(2); int a = digitalRead(v[0]);
    pinMode(v[0], INPUT_PULLUP); delay(2); int b = digitalRead(v[0]); pinMode(v[0], INPUT);
    Serial.printf("OK %d %d\n", a, b);
  } else if (!strcmp(c, "b")) {                      // BUSY during and after a reset: microseconds high after release
    digitalWrite(RST_, LOW); delay(2); int a = digitalRead(BUSY_); digitalWrite(RST_, HIGH);
    uint32_t t = micros(), hi = 0, last = 0; while (micros() - t < 50000) if (digitalRead(BUSY_)) { hi++; last = micros() - t; }
    Serial.printf("OK in_reset=%d high_reads=%u last_high_us=%u\n", a, hi, last);
  } else if (!strcmp(c, "y") && h) {                 // like "x" but software SPI, slow; restores the hardware SPI after it
    static uint8_t b[64]; size_t k = min<size_t>(strlen(h) / 2, 64);
    for (size_t i = 0; i < k; i++) { char d[3] = {h[2 * i], h[2 * i + 1], 0}; b[i] = strtoul(d, nullptr, 16); }
    SPI.endTransaction(); SPI.end(); pinMode(SCK_, OUTPUT); digitalWrite(SCK_, LOW); pinMode(MOSI_, OUTPUT); pinMode(MISO_, INPUT);
    ready(); digitalWrite(CS_, LOW); delayMicroseconds(5);
    for (size_t i = 0; i < k; i++) { uint8_t q = 0;
      for (int j = 7; j >= 0; j--) { digitalWrite(MOSI_, b[i] >> j & 1); delayMicroseconds(2); digitalWrite(SCK_, HIGH); delayMicroseconds(2); q = q << 1 | digitalRead(MISO_); digitalWrite(SCK_, LOW); }
      b[i] = q; }
    digitalWrite(CS_, HIGH);
    SPI.begin(SCK_, MISO_, MOSI_, -1); SPI.beginTransaction(SPISettings(hz, MSBFIRST, SPI_MODE0));
    Serial.print("OK "); hex(b, k); Serial.println();
  } else if (!strcmp(c, "w")) {                      // drive one pin: pin, level
    pinMode(v[0], OUTPUT); digitalWrite(v[0], v[1]); Serial.println("OK");
  } else if (!strcmp(c, "t")) {                      // self test with plain GPIO and read-back; restart the board afterwards
    int o[3] = {CS_, SCK_, MOSI_}, bad[3] = {0};
    for (int i = 0; i < 3; i++) { gpio_reset_pin((gpio_num_t)o[i]); gpio_set_direction((gpio_num_t)o[i], GPIO_MODE_INPUT_OUTPUT); gpio_set_level((gpio_num_t)o[i], i == 0); }
    gpio_reset_pin((gpio_num_t)MISO_); gpio_set_direction((gpio_num_t)MISO_, GPIO_MODE_INPUT); gpio_set_pull_mode((gpio_num_t)MISO_, v[0] ? GPIO_PULLUP_ONLY : GPIO_PULLDOWN_ONLY);
    auto put = [&](int i, int l) { gpio_set_level((gpio_num_t)o[i], l); delayMicroseconds(3); if (gpio_get_level((gpio_num_t)o[i]) != l) bad[i]++; };
    for (int k = 0; k < 100; k++) for (int i = 0; i < 3; i++) { put(i, k & 1); }
    put(1, 0); put(0, 1); delay(1);
    uint8_t tx[2][2] = {{0xC0, 0}, {0x84, 0}}, rx[2] = {0};
    for (int m = 0; m < 2; m++) { put(0, 0); delayMicroseconds(200);
      for (int j = 15; j >= 0; j--) { put(2, tx[m][1 - j / 8] >> (j & 7) & 1); put(1, 1); rx[m] = rx[m] << 1 | gpio_get_level((gpio_num_t)MISO_); put(1, 0); }
      put(0, 1); delay(5); }
    Serial.printf("OK readback errors cs=%d sck=%d mosi=%d status=%02x busy_after_sleep=%d\n", bad[0], bad[1], bad[2], rx[0], digitalRead(BUSY_));
  } else if (!strcmp(c, "e")) { digitalWrite(RXEN_, v[0]); Serial.println("OK"); }
  else if (!strcmp(c, "x") && h) {                   // raw transaction: hex bytes, returns MISO
    static uint8_t b[260]; size_t k = strlen(h) / 2; if (k > 260) { Serial.println("ERR long"); return; }
    for (size_t i = 0; i < k; i++) { char d[3] = {h[2 * i], h[2 * i + 1], 0}; b[i] = strtoul(d, nullptr, 16); }
    if (!xfer(b, k)) { Serial.println("ERR busy"); return; }
    Serial.print("OK "); hex(b, k); Serial.println();
  } else if (!strcmp(c, "d")) {                      // register read: address, count (at most 256)
    static uint8_t b[256]; size_t k = min<uint32_t>(v[1], 256);
    if (!rdreg(v[0], b, k)) { Serial.println("ERR busy"); return; }
    Serial.print("OK "); hex(b, k); Serial.println();
  } else if (!strcmp(c, "s")) {                      // activity: address, count (at most 64), reads -> changes, and, or per byte
    static uint8_t b[64], p[64], a[64], o[64]; static uint32_t ch[64]; size_t k = min<uint32_t>(v[1], 64);
    memset(ch, 0, sizeof ch); memset(a, 255, 64); memset(o, 0, 64);
    for (uint32_t r = 0; r < v[2]; r++) {
      if (!rdreg(v[0], b, k)) { Serial.println("ERR busy"); return; }
      for (size_t i = 0; i < k; i++) { if (r && b[i] != p[i]) ch[i]++; a[i] &= b[i]; o[i] |= b[i]; }
      memcpy(p, b, k);
    }
    Serial.print("OK"); for (size_t i = 0; i < k; i++) if (ch[i]) Serial.printf(" %04x:%u:%02x:%02x", (unsigned)(v[0] + i), ch[i], a[i], o[i]);
    Serial.println();
  } else if (!strcmp(c, "c")) {                      // capture: address, width (1..8), reads -> BIN bytes microseconds
    uint32_t w = constrain(v[1], 1u, 8u), k = min<uint32_t>(v[2], sizeof cap / w), t = micros(); bool ok = true;
    for (uint32_t i = 0; ok && i < k; i++) ok = rdreg(v[0], cap + i * w, w);
    t = micros() - t; if (!ok) { Serial.println("ERR busy"); return; }
    Serial.printf("BIN %u %u\n", k * w, t);
    for (size_t i = 0; i < k * w;) i += Serial.write(cap + i, min<size_t>(512, k * w - i));
  } else Serial.println("ERR ?");
}
void setup() {
  Serial.setRxBufferSize(2048); Serial.begin(115200);
  pinMode(CS_, OUTPUT); digitalWrite(CS_, HIGH); pinMode(RST_, OUTPUT); digitalWrite(RST_, HIGH);
  pinMode(BUSY_, INPUT); pinMode(DIO1_, INPUT); pinMode(RXEN_, OUTPUT); digitalWrite(RXEN_, LOW);
  SPI.begin(SCK_, MISO_, MOSI_, -1); SPI.beginTransaction(SPISettings(hz, MSBFIRST, SPI_MODE0));
}
void loop() {
  static char l[600]; static size_t n = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { l[n] = 0; n = 0; run(l); } else if (ch != '\r' && n < sizeof l - 1) l[n++] = ch;
  }
}
