// SPI probe for the SX1262 on the Seeed Wio-SX1262 (XIAO ESP32-S3 kit).
// Text commands, one per line. It sends nothing to the radio on its own, except what "R" does.
#include <Arduino.h>
#include <SPI.h>
#include <driver/gpio.h>
#include <esp_rom_gpio.h>
#include <soc/gpio_sig_map.h>
#include <soc/gpio_reg.h>
#include <driver/dedic_gpio.h>
#include <driver/pulse_cnt.h>
#include <soc/pcnt_struct.h>
#include <hal/wdt_hal.h>
#include <esp_task_wdt.h>
#include <soc/spi_struct.h>
#include <driver/spi_slave.h>
#include <soc/gdma_struct.h>
#include <rom/lldesc.h>
#include <dsps_dotprod.h>

static const int SCK_ = 7, MISO_ = 8, MOSI_ = 9;
static int CS_ = 41, RST_ = 42, BUSY_ = 40, DIO1_ = 39, RXEN_ = 38;  // board-to-board connector; "m" changes them
static uint32_t hz = 8000000;
static uint8_t cap[131072] __attribute__((aligned(64)));

static bool nobusy_ = false;  // "N 1": do not wait for BUSY (register access while code of ours runs in the radio)
static bool ready(uint32_t us = 20000) {
  if (nobusy_) return true;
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
static void wrreg(uint16_t a, uint8_t v) { uint8_t b[4] = {0x0D, (uint8_t)(a >> 8), (uint8_t)a, v}; xfer(b, 4); }
static uint8_t stat() { uint8_t b[2] = {0xC0, 0}; return xfer(b, 2) ? b[1] : 0; }
static uint8_t ref_[4096], live_[4096];  // activity of 0x0000-0x0fff: xor accumulated against the first pass
static bool pass(uint8_t *acc, bool first) {
  uint8_t b[64];
  for (int a = 0; a < 4096; a += 64) { if (!rdreg(a, b, 64)) return false; if (first) memcpy(ref_ + a, b, 64); else for (int i = 0; i < 64; i++) acc[a + i] |= b[i] ^ ref_[a + i]; }
  return true;
}
static void hex(const uint8_t *b, size_t n) { for (size_t i = 0; i < n; i++) Serial.printf("%02x", b[i]); }

// Logic capture with the CPU's dedicated GPIO inputs: bit 0 DIO1, bit 1 BUSY, bit 2 MISO. Returns CPU cycles.
static uint32_t IRAM_ATTR logic(uint8_t *p, uint32_t blocks) {
  uint32_t t0, t1, v; portDISABLE_INTERRUPTS();
#define S1(o) "ee.get_gpio_in %1\n s8i %1, %0, " #o "\n"
#define S8(a,b,c,d,e,f,g,h) S1(a) S1(b) S1(c) S1(d) S1(e) S1(f) S1(g) S1(h)
  asm volatile("rsr.ccount %0" : "=r"(t0));
  asm volatile("loopnez %2, 1f\n"
    S8(0,1,2,3,4,5,6,7) S8(8,9,10,11,12,13,14,15) S8(16,17,18,19,20,21,22,23) S8(24,25,26,27,28,29,30,31)
    "addi %0, %0, 32\n 1:\n" : "+r"(p), "=&r"(v) : "r"(blocks) : "memory");
  asm volatile("rsr.ccount %0" : "=r"(t1)); portENABLE_INTERRUPTS(); return t1 - t0;
}
// Continuous one bit I/Q. The radio's 16 MHz clock (BUSY) is counted by PCNT, so the sample index cannot slip.
static const int WRAP = 32000;
static volatile uint32_t head_, tail_, over_; static volatile bool go_; static uint32_t step_, hist_[256], want_; static int phase_, trim_;
static inline uint32_t IRAM_ATTR pins() { uint32_t v; asm volatile("ee.get_gpio_in %0" : "=r"(v)); return v; }
static inline uint32_t IRAM_ATTR level(uint32_t want) {  // MISO while BUSY is stable at the wanted level (0 or 2)
  uint32_t a, b; do { a = pins(); b = pins(); } while ((a & 2) != want || (b & 2) != want); return a >> 2 & 1;
}
static bool bundle() {  // dedicated inputs belong to the core that creates them, so one bundle per core
  static dedic_gpio_bundle_handle_t buns[2] = {nullptr, nullptr}; dedic_gpio_bundle_handle_t &bun = buns[xPortGetCoreID()]; if (bun) return true;
  int io[3] = {DIO1_, BUSY_, MISO_}; dedic_gpio_bundle_config_t k = {}; k.gpio_array = io; k.array_size = 3; k.flags.in_en = 1; return dedic_gpio_new_bundle(&k, &bun) == ESP_OK;
}
static void IRAM_ATTR sampler(void *) {
  if (!bundle()) { go_ = false; vTaskDelete(nullptr); }
  wdt_hal_context_t w = {}; w.inst = WDT_MWDT1; w.mwdt_dev = &TIMERG1; wdt_hal_write_protect_disable(&w); wdt_hal_disable(&w); wdt_hal_write_protect_enable(&w);
  portDISABLE_INTERRUPTS();
  uint32_t last = level(2); int lc = 0; memset(hist_, 0, sizeof hist_);
  for (uint32_t t = 0, n = 0; t < 400000 && n < 2000; t++) {  // where in the frame do changes happen?
    uint32_t x = level(2); int c = PCNT.cnt_unit[0].val & 0xFFFF, g = c - lc; if (g < 0) g += WRAP; if (x != last && g < 6) { hist_[c % step_]++; n++; } last = x; lc = c;
  }
  int best = 0; for (uint32_t i = 0; i < step_; i++) if (hist_[i] > hist_[best]) best = i;
  phase_ = best; int target = (best + step_ / 2 + step_ + trim_) % step_; int c = PCNT.cnt_unit[0].val & 0xFFFF; target += (c / step_ + 2) * step_; target %= WRAP;
  uint32_t h = 0, acc = 0;
  for (uint32_t n = 0; n < want_ && go_; n++) {
    uint32_t guard = 0; int d;
    while ((d = ((PCNT.cnt_unit[0].val & 0xFFFF) - target + WRAP) % WRAP) >= WRAP / 2) if (++guard > 1000000) { go_ = false; break; }
    if (d >= (int)step_ / 2 - 2) over_ |= 0x80000000;       // late: the sample may be wrong
    acc |= (level(2) | level(0) << 1) << (n & 3) * 2; target += step_; if (target >= WRAP) target -= WRAP;
    if ((n & 3) == 3) { if (h - tail_ >= sizeof cap) over_++; else cap[h % sizeof cap] = acc; h++; head_ = h; acc = 0; }
  }
  go_ = false; portENABLE_INTERRUPTS(); vTaskDelete(nullptr);
}
static void raw4(uint16_t a, uint8_t v) { uint8_t b[4] = {0x0D, (uint8_t)(a >> 8), (uint8_t)a, v}; digitalWrite(CS_, LOW); SPI.transferBytes(b, b, 4); digitalWrite(CS_, HIGH); delayMicroseconds(5); }
// Transmit burst: carrier on, then one register write per step, then standby. Bounded here, so a lost host cannot leave the carrier on.
static const uint32_t TX_MAX_US = 200000;
static void burst(uint16_t reg, uint32_t w, uint32_t n, uint32_t cyc) {
  uint8_t on[1] = {0xD1}, off[2] = {0x80, 0}, b[8]; uint32_t mhz = getCpuFrequencyMhz(), late = 0, i = 0; bool ok = xfer(on, 1) && ready();
  delayMicroseconds(300); uint32_t t0 = micros(), c = ESP.getCycleCount();
  for (; ok && i < n && micros() - t0 < TX_MAX_US; i++) {
    b[0] = 0x0D; b[1] = reg >> 8; b[2] = reg; memcpy(b + 3, cap + i * w, w);
    int32_t d = ESP.getCycleCount() - c; if (d > (int32_t)cyc) late++; while ((int32_t)(ESP.getCycleCount() - c) < 0) {}
    if (reg) { digitalWrite(CS_, LOW); SPI.transferBytes(b, b, w + 3); digitalWrite(CS_, HIGH); }
    c += cyc;
  }
  uint32_t us = micros() - t0; if (!xfer(off, 2)) { digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); }  // no answer: reset ends the transmission
  uint8_t st = stat(); if ((st >> 4 & 7) == 6) { digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); }
  Serial.printf("OK steps=%u us=%u late=%u status=%02x cpu=%u\n", i, us, late, st, mhz);
}
// Register write without the driver's overhead; the bus must be idle and already configured by SPI.beginTransaction
static inline void IRAM_ATTR fastwr(uint32_t reg, uint32_t w, uint32_t le) {  // le: the data bytes, first one in the low byte
  static uint32_t end = 0; while (ESP.getCycleCount() - end < 48) {}  // NSS must stay high for at least 125 ns, or two writes merge
  GPSPI2.data_buf[0] = 0x0D | (reg >> 8) << 8 | (reg & 0xFF) << 16 | (le & 0xFF) << 24; GPSPI2.data_buf[1] = le >> 8;
  GPSPI2.ms_dlen.ms_data_bitlen = (3 + w) * 8 - 1; GPSPI2.cmd.update = 1; while (GPSPI2.cmd.update) {}
  REG_WRITE(GPIO_OUT1_W1TC_REG, 1u << (CS_ - 32)); GPSPI2.cmd.usr = 1; while (GPSPI2.cmd.usr) {} for (int i = 0; i < 4; i++) asm volatile("nop"); REG_WRITE(GPIO_OUT1_W1TS_REG, 1u << (CS_ - 32)); end = ESP.getCycleCount();
}
// Polar burst: per step 4 bytes, power code (dB above -9 dBm) and the bytes for 0x088c-0x088e. The power limit is enforced here.
static const uint8_t MAX_CODE = 15;  // +6 dBm
static void IRAM_ATTR polar(uint32_t n, uint32_t cyc) {
  uint8_t on[1] = {0xD1}, off[2] = {0x80, 0}; bool ok = xfer(on, 1) && ready(); delayMicroseconds(300);
  uint32_t late = 0, i = 0, last = 0, lim = TX_MAX_US * getCpuFrequencyMhz(); portDISABLE_INTERRUPTS(); uint32_t t0 = ESP.getCycleCount(), c = t0;
  for (; ok && i < n && ESP.getCycleCount() - t0 < lim; i++) {
    const uint8_t *q = cap + 4 * i; uint32_t a = q[0] > MAX_CODE ? MAX_CODE : q[0], f = q[1] | q[2] << 8 | q[3] << 16;
    while ((int32_t)(ESP.getCycleCount() - c) < 0) {} if (ESP.getCycleCount() - c > 40) late++;
    uint32_t w = 0x39000000 | q[1] << 16 | q[2] << 8 | q[3]; if (w < 959866470u || w > 972239667u) break;  // 915.4 to 927.2 MHz, 0x088b is 0x39 in this band
    fastwr(0x088C, 3, f); c += cyc;                     // frequency first, at a fixed time: a late write is a phase error that stays
    if (a != last) { fastwr(0x0883, 1, 0x80 | a); last = a; }
  }
  uint32_t us = (ESP.getCycleCount() - t0) / getCpuFrequencyMhz(); fastwr(0x0883, 1, 0x80); portENABLE_INTERRUPTS();
  if (!xfer(off, 2) || (stat() >> 4 & 7) == 6) { digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); }
  Serial.printf("OK steps=%u us=%u late=%u status=%02x\n", i, us, late, stat());
}
// Converter stream: 32 Mbit/s (0x0587 = 0x47) by circular DMA -> 4 MSa/s real -> 250 kSa/s complex around the 250 kHz intermediate frequency, int16 I, Q
static const int NDESC = 64, DSZ = sizeof cap / NDESC, NT = 128;
static DRAM_ATTR lldesc_t desc_[NDESC]; static int16_t tab_[4][256], hi_[NT] __attribute__((aligned(16))), hq_[NT] __attribute__((aligned(16)));
static uint8_t out_[65536]; static volatile uint32_t oh_, ot_, lost_, busy_, fill_; static int sh_, w8_; static volatile int ch_;
static void tables() {
  float h[32] = {1}, g[32]; for (int k = 0; k < 4; k++) { memset(g, 0, sizeof g); for (int i = 0; i < 32; i++) for (int j = 0; j < 8 && i + j < 32; j++) g[i + j] += h[i] / 8; memcpy(h, g, sizeof h); }
  for (int j = 0; j < 4; j++) for (int b = 0; b < 256; b++) { float a = 0; for (int i = 0; i < 8; i++) a += h[8 * j + i] * (b >> (7 - i) & 1 ? 1 : -1); tab_[j][b] = lroundf(a * 16384); }
  float q[NT], sum = 0; for (int i = 0; i < NT; i++) { float x = i - (NT - 1) / 2.f, w = .42f - .5f * cosf(2 * PI * i / (NT - 1)) + .08f * cosf(4 * PI * i / (NT - 1)); q[i] = sinf(2 * PI * 110e3f / 4e6f * x) / x * w; sum += q[i]; }
  for (int i = 0; i < NT; i++) { hi_[i] = lroundf(q[i] / sum * 32767 * cosf(2 * PI * i / 16)); hq_[i] = lroundf(-q[i] / sum * 32767 * sinf(2 * PI * i / 16)); }
}
static void IRAM_ATTR decimator(void *) {
  static int16_t x[NT + DSZ] __attribute__((aligned(16))); memset(x, 0, sizeof x); uint32_t done = 0, seen = 0, last = 0, t0 = ESP.getCycleCount(), used = 0; uint8_t p0 = 0, p1 = 0, p2 = 0; uint32_t idle = millis();
  while (go_) {
    uint32_t cur = ((GDMA.channel[ch_].in.dscr & 0xFFFFF) - ((uint32_t)desc_ & 0xFFFFF)) / sizeof(lldesc_t); if (cur >= NDESC) cur = last;
    seen += (cur - last) & (NDESC - 1); if (cur != last) idle = millis(); last = cur; if (millis() - idle > 500) break;
    if ((int32_t)(seen - done) < 3) { continue; }      // stay two blocks behind the DMA
    uint32_t f = seen - done; if (f > fill_) fill_ = f; if (f > NDESC - 3) { lost_ += f - 4; done = seen - 4; }
    uint32_t c0 = ESP.getCycleCount(); const uint8_t *b = cap + (done % NDESC) * DSZ; int16_t *o = x + NT; done++;
    for (int i = 0; i < DSZ; i++) { uint8_t v = b[i]; *o++ = tab_[0][p0] + tab_[1][p1] + tab_[2][p2] + tab_[3][v]; p0 = p1; p1 = p2; p2 = v; }
    for (int i = 0; i < DSZ; i += 16) {
      uint32_t w = oh_; if (w - ot_ > sizeof out_ - 4) { over_++; continue; }
      int16_t *d = (int16_t *)(out_ + w % sizeof out_), a[2]; int16_t *e = w8_ ? a : d; dsps_dotprod_s16(x + i + 16, hi_, e, NT, sh_); dsps_dotprod_s16(x + i + 16, hq_, e + 1, NT, sh_);
      if (w8_) { int8_t *c = (int8_t *)d; for (int k = 0; k < 2; k++) { int y = (a[k] + 128) >> 8; c[k] = y > 127 ? 127 : y; } oh_ = w + 2; } else oh_ = w + 4;
    }
    memcpy(x, x + DSZ, NT * 2); used += (ESP.getCycleCount() - c0) >> 8;
  }
  busy_ = used / ((ESP.getCycleCount() - t0) / 25600 + 1); go_ = false; vTaskDelete(nullptr);
}
static bool slave(int mode) {  // SPI3 as slave: clock MISO, data DIO1, select made by constants
  static int have = -1; if (have == mode) return true; if (have >= 0) spi_slave_free(SPI3_HOST); have = -1;
  spi_bus_config_t b = {}; b.mosi_io_num = DIO1_; b.miso_io_num = -1; b.sclk_io_num = MISO_; b.quadwp_io_num = b.quadhd_io_num = -1; b.max_transfer_sz = 32768;
  spi_slave_interface_config_t k = {}; k.mode = mode & 3; k.spics_io_num = 1; k.queue_size = 1;  // GPIO1 is only read, and replaced by a constant
  if (spi_slave_initialize(SPI3_HOST, &b, &k, SPI_DMA_CH_AUTO) != ESP_OK) return false; have = mode; return true;
}
static void select(bool on) { esp_rom_gpio_connect_in_signal(on ? GPIO_MATRIX_CONST_ZERO_INPUT : GPIO_MATRIX_CONST_ONE_INPUT, SPI3_CS0_IN_IDX, false); }
static void linear(uint32_t want, int sh, bool w8) {  // want: samples; w8: 8 bit instead of 16 bit components
  static bool ready_ = false; if (!ready_) { tables(); ready_ = true; } uint8_t o; if (!slave(1) || !rdreg(0x587, &o, 1)) { Serial.println("ERR setup"); return; }
  for (int i = 0; i < NDESC; i++) { desc_[i] = {}; desc_[i].size = DSZ; desc_[i].owner = 1; desc_[i].buf = cap + i * DSZ; desc_[i].qe.stqe_next = &desc_[(i + 1) % NDESC]; }
  select(false); static WORD_ALIGNED_ATTR DMA_ATTR uint8_t dummy[64]; static spi_slave_transaction_t t; t = {}; t.length = 512; t.rx_buffer = dummy;
  if (spi_slave_queue_trans(SPI3_HOST, &t, 0) != ESP_OK) { Serial.println("ERR queue"); return; } delayMicroseconds(100);
  ch_ = -1; for (int i = 0; i < 5; i++) if (GDMA.channel[i].in.peri_sel.sel == 1) ch_ = i; if (ch_ < 0) { Serial.println("ERR channel"); return; }
  auto &d = GDMA.channel[ch_].in; d.link.stop = 1; d.conf0.in_rst = 1; d.conf0.in_rst = 0; d.link.addr = (uint32_t)desc_ & 0xFFFFF; d.link.start = 1;
  oh_ = ot_ = lost_ = over_ = busy_ = fill_ = 0; sh_ = sh; w8_ = w8; const uint32_t bs = w8 ? 2 : 4; raw4(0x587, 0x47); delayMicroseconds(60); Serial.printf("BIN %u\n", want * bs); Serial.flush(); go_ = true; select(true);
  xTaskCreatePinnedToCore(decimator, "dec", 4096, nullptr, 20, nullptr, 1 - xPortGetCoreID()); uint32_t n = 0, idle = millis(), end = want * bs;
  while (n < end) { uint32_t k = oh_ - n; if (!k) { if (!go_ || millis() - idle > 1000) break; continue; } idle = millis(); k = min<uint32_t>(min<uint32_t>(k, end - n), min<uint32_t>(4096, sizeof out_ - n % sizeof out_)); n += Serial.write(out_ + n % sizeof out_, k); ot_ = n; }
  go_ = false; delay(3); select(false); raw4(0x587, o); d.link.stop = 1; spi_slave_transaction_t *q; esp_err_t e = spi_slave_get_trans_result(SPI3_HOST, &q, pdMS_TO_TICKS(100));
  for (uint32_t z = n; z < end; z++) Serial.write((uint8_t)0);
  Serial.printf("OK sent=%u blocks_lost=%u usb_lost=%u fill=%u/%d cpu=%u%% end=%d\n", n / bs, lost_, over_, fill_, NDESC, busy_, e);
}
static void run(char *l) {
  char *sv, *c = strtok_r(l, " ", &sv); if (!c) return;
  uint32_t v[6] = {0}; char *h = nullptr; int n = 0;
  for (char *t; n < 6 && (t = strtok_r(nullptr, " ", &sv)); n++) { if (!n) h = t; v[n] = strtoul(t, nullptr, 0); }
  if (!strcmp(c, "p")) Serial.printf("OK sx1262-probe busy=%d dio1=%d\n", digitalRead(BUSY_), digitalRead(DIO1_));
  else if (!strcmp(c, "R")) {                        // hardware reset, nothing else
    digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); delay(10);
    Serial.println(ready(100000) ? "OK" : "ERR busy");
  } else if (!strcmp(c, "N")) {                      // 1: ignore BUSY, 0: wait for it
    nobusy_ = v[0]; Serial.println("OK");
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
  } else if (!strcmp(c, "B")) {                      // baseline activity: passes
    if (!v[1]) memset(live_, 0, sizeof live_); bool ok = pass(live_, true); for (uint32_t i = 0; ok && i < v[0]; i++) ok = pass(live_, false);
    int k = 0; for (uint8_t x : live_) k += x != 0; Serial.printf(ok ? "OK %d\n" : "ERR busy %d\n", k);
  } else if (!strcmp(c, "F")) {                      // flip the 8 bits of a register, one at a time: address, passes -> per writable bit the newly live bytes
    static uint8_t acc[4096]; uint8_t o, q; uint8_t s0 = stat(); rdreg(v[0], &o, 1); Serial.printf("OK %02x", o);
    for (int bit = 0; bit < 8; bit++) {
      wrreg(v[0], o ^ 1 << bit); rdreg(v[0], &q, 1); bool wr = (q ^ o) >> bit & 1; if (!wr) { wrreg(v[0], o); continue; }
      delayMicroseconds(300); memset(acc, 0, sizeof acc); bool ok = pass(acc, true); for (uint32_t i = 0; ok && i < v[1]; i++) ok = pass(acc, false);
      uint8_t s1 = stat(); wrreg(v[0], o); uint8_t s2 = stat(); Serial.printf(" b%d", bit);
      if (!ok || (s1 ^ s0) & 0x70 || (s2 ^ s0) & 0x70) { Serial.printf(":LOST%02x%02x", s1, s2); break; }
      int k = 0; for (int i = 0; i < 4096; i++) if (acc[i] && !live_[i] && i != (int)v[0] && k++ < 24) Serial.printf(",%03x:%02x", i, acc[i]); if (k > 24) Serial.printf(",+%d", k - 24);
    }
    Serial.println();
  } else if (!strcmp(c, "h")) {                      // edges on DIO1 and BUSY without SPI traffic: microseconds -> samples, edges, high counts
    uint32_t e[2] = {0}, hi[2] = {0}, k = 0, t = micros(), m[2] = {1u << (DIO1_ - 32), 1u << (BUSY_ - 32)}, p = REG_READ(GPIO_IN1_REG);
    while (micros() - t < v[0]) for (int j = 0; j < 64; j++, k++) { uint32_t q = REG_READ(GPIO_IN1_REG); for (int i = 0; i < 2; i++) { if ((q ^ p) & m[i]) e[i]++; if (q & m[i]) hi[i]++; } p = q; }
    Serial.printf("OK %u %u %u %u %u\n", k, e[0], hi[0], e[1], hi[1]);
  } else if (!strcmp(c, "D")) {                      // logic capture: samples, register to set for its duration, value (register 0: none) -> BIN bytes cycles MHz
    if (!bundle()) { Serial.println("ERR bundle"); return; }
    uint32_t nb = min<uint32_t>(v[0], sizeof cap) / 32; uint8_t o = 0;
    if (v[1]) { if (!rdreg(v[1], &o, 1)) { Serial.println("ERR busy"); return; } wrreg(v[1], v[2]); delayMicroseconds(50); }
    uint32_t cy = logic(cap, nb);
    if (v[1]) { uint8_t b[4] = {0x0D, (uint8_t)(v[1] >> 8), (uint8_t)v[1], o}; digitalWrite(CS_, LOW); SPI.transferBytes(b, b, 4); digitalWrite(CS_, HIGH); delayMicroseconds(5); }  // BUSY may carry something else here
    Serial.printf("BIN %u %u %u\n", nb * 32, cy, getCpuFrequencyMhz()); for (size_t i = 0; i < nb * 32;) i += Serial.write(cap + i, min<size_t>(512, nb * 32 - i));
  } else if (!strcmp(c, "A")) {                      // converter bits: value for 0x0587, SPI mode 0-3, bytes (at most 32704). SPI3 as slave, clocked by the radio on MISO, data DIO1 -> BIN bytes
    uint32_t nb = min<uint32_t>(v[2], 32704) & ~63u; if (!slave(v[1])) { Serial.println("ERR slave"); return; }
    esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ONE_INPUT, SPI3_CS0_IN_IDX, false);
    static spi_slave_transaction_t t; t = {}; t.length = nb * 8; t.rx_buffer = cap; memset(cap, 0, nb); uint8_t o = 0;
    if (!rdreg(0x587, &o, 1) || spi_slave_queue_trans(SPI3_HOST, &t, 0) != ESP_OK) { Serial.println("ERR queue"); return; }
    wrreg(0x587, v[0]); delayMicroseconds(60);
    esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ZERO_INPUT, SPI3_CS0_IN_IDX, false); delayMicroseconds(nb / 4 + 40);
    esp_rom_gpio_connect_in_signal(GPIO_MATRIX_CONST_ONE_INPUT, SPI3_CS0_IN_IDX, false);
    uint8_t b[4] = {0x0D, 0x05, 0x87, o}; digitalWrite(CS_, LOW); SPI.transferBytes(b, b, 4); digitalWrite(CS_, HIGH); delayMicroseconds(5);
    spi_slave_transaction_t *d; if (spi_slave_get_trans_result(SPI3_HOST, &d, pdMS_TO_TICKS(100)) != ESP_OK) { Serial.println("ERR result"); return; }
    Serial.printf("BIN %u %u\n", nb, (unsigned)d->trans_len); for (size_t i = 0; i < nb;) i += Serial.write(cap + i, min<size_t>(512, nb - i));
  } else if (!strcmp(c, "H")) {                      // hopping LoRa receive: number of channel words in the buffer (big endian, first one is where to wait), us from payload start to the first jump, us between jumps, jumps -> state and times
    uint32_t n = v[0], t0 = millis(), k = 0; uint8_t q = 0, b[7] = {0x0D, 0x08, 0x8B}; if (!n || n > 64) { Serial.println("ERR"); return; }
    auto go = [&](uint32_t i) { memcpy(b + 3, cap + 4 * (i % n), 4); uint8_t o[7]; memcpy(o, b, 7); xfer(o, 7); };
    go(0); while (millis() - t0 < 400) { rdreg(0x773, &q, 1); if (q != 5) break; }
    while (millis() - t0 < 800) { rdreg(0x773, &q, 1); if (q == 5) break; } uint32_t a = micros(); if (q != 5) { Serial.println("OK none"); return; }
    for (k = 1; k <= v[3]; k++) { while (micros() - a < v[1] + (k - 1) * v[2]) {} go(k); }
    uint32_t e = millis(); uint8_t f[4]; do { f[0] = 0x12; f[1] = f[2] = f[3] = 0; xfer(f, 4); } while (!(f[3] & 2) && millis() - e < 80);
    uint32_t us = micros() - a; go(0); Serial.printf("OK irq=%02x%02x us=%u\n", f[2], f[3], us);
  } else if (!strcmp(c, "W")) {                      // fast scan in FSK receive: first frequency word, word step, steps, settling time in us, reads per step -> BIN bytes us, per step the strongest and the last 0x08be
    uint32_t n = min<uint32_t>(v[2], sizeof cap / 2), t0 = micros();
    for (uint32_t i = 0; i < n; i++) {
      uint32_t w = v[0] + i * v[1]; uint8_t b[7] = {0x0D, 0x08, 0x8B, (uint8_t)(w >> 24), (uint8_t)(w >> 16), (uint8_t)(w >> 8), (uint8_t)w}, q = 255, m = 255; if (!xfer(b, 7)) { Serial.println("ERR busy"); return; }
      delayMicroseconds(v[3]); for (uint32_t k = 0; k < v[4]; k++) { rdreg(0x8BE, &q, 1); if (q < m) m = q; } cap[2 * i] = m; cap[2 * i + 1] = q;
    }
    uint32_t us = micros() - t0; Serial.printf("BIN %u %u\n", n * 2, us); for (size_t i = 0; i < n * 2;) i += Serial.write(cap + i, min<size_t>(512, n * 2 - i));
  } else if (!strcmp(c, "L")) { linear(v[0], v[1], v[2]);   // linear stream: samples at 250 kSa/s, gain as a power of two, 1 for 8 bit -> BIN bytes, int16 I, Q, then a status line
  } else if (!strcmp(c, "S")) {                      // stream: samples (multiple of 4), clocks per sample, value for 0x0587, shift of the sampling instant in clocks (0 to step - 1) -> BIN bytes, data, then a status line
    static pcnt_unit_handle_t u = nullptr;
    if (!u) {
      pcnt_unit_config_t uc = {}; uc.high_limit = WRAP; uc.low_limit = -1; pcnt_new_unit(&uc, &u);
      pcnt_chan_config_t cc = {}; cc.edge_gpio_num = BUSY_; cc.level_gpio_num = -1; pcnt_channel_handle_t ch; pcnt_new_channel(u, &cc, &ch);
      pcnt_channel_set_edge_action(ch, PCNT_CHANNEL_EDGE_ACTION_INCREASE, PCNT_CHANNEL_EDGE_ACTION_HOLD); pcnt_unit_enable(u);
    }
    if (!bundle()) { Serial.println("ERR bundle"); return; }
    uint8_t o; if (!rdreg(0x587, &o, 1)) { Serial.println("ERR busy"); return; }
    want_ = v[0] & ~3u; step_ = v[1]; trim_ = (int)v[3]; if (!step_ || step_ > 256 || WRAP % step_) { Serial.println("ERR step"); return; }
    raw4(0x587, v[2]); pcnt_unit_clear_count(u); pcnt_unit_start(u); head_ = tail_ = over_ = 0; go_ = true;
    Serial.printf("BIN %u\n", want_ / 4); Serial.flush();
    xTaskCreatePinnedToCore(sampler, "iq", 4096, nullptr, 20, nullptr, 1 - xPortGetCoreID());
    uint32_t t = 0, idle = millis();
    while (t < want_ / 4) {
      uint32_t k = head_ - t; if (!k) { if (!go_ && head_ == t) break; if (millis() - idle > 2000) { go_ = false; break; } continue; }
      idle = millis(); k = min<uint32_t>(k, min<uint32_t>(512, sizeof cap - t % sizeof cap)); size_t q = Serial.write(cap + t % sizeof cap, k); t += q; tail_ = t;
    }
    go_ = false; delay(2); raw4(0x587, o); pcnt_unit_stop(u);
    for (uint32_t z = t; z < want_ / 4; z++) Serial.write((uint8_t)0);
    uint32_t tot = 0; for (uint32_t i = 0; i < step_; i++) tot += hist_[i];
    Serial.printf("OK sent=%u lost=%u late=%u phase=%d share=%u/%u\n", t, over_ & 0x7FFFFFFF, over_ >> 31, phase_, hist_[phase_], tot);
  } else if (!strcmp(c, "U")) {                      // upload bytes to the buffer: count (at most 1024 at once), offset, then the bytes
    uint32_t k = min<uint32_t>(v[0], 1024), at = min<uint32_t>(v[1], sizeof cap - 1024), g = 0, t = millis(); Serial.println("OK go");
    while (g < k && millis() - t < 3000) { int q = Serial.available(); if (q > 0) { g += Serial.readBytes(cap + at + g, min<uint32_t>(q, k - g)); t = millis(); } }
    Serial.printf(g == k ? "OK %u\n" : "ERR short %u\n", g);
  } else if (!strcmp(c, "T")) {                      // burst: register (0: plain carrier), width, steps, CPU cycles per step
    if (!v[3] || v[1] > 4 || (v[0] && (v[0] < 0x88B || v[0] + v[1] > 0x88F))) { Serial.println("ERR"); return; } burst(v[0], v[1], min<uint32_t>(v[2], v[1] ? sizeof cap / v[1] : 200000), v[3]);
  } else if (!strcmp(c, "q")) {                      // test of the fast write in standby: register, value of 3 bytes -> read back
    fastwr(v[0], 3, v[1]); fastwr(v[0] + 3, 1, v[2]); delayMicroseconds(5); uint8_t b[4]; rdreg(v[0], b, 4); Serial.print("OK "); hex(b, 4); Serial.println();
  } else if (!strcmp(c, "P")) {                      // polar burst from the buffer: steps, CPU cycles per step
    if (!v[1]) { Serial.println("ERR"); return; } polar(min<uint32_t>(v[0], sizeof cap / 4), v[1]);
  } else if (!strcmp(c, "e")) { digitalWrite(RXEN_, v[0]); Serial.println("OK"); }
  else if (!strcmp(c, "x") && h) {                   // raw transaction: hex bytes, returns MISO
    static uint8_t b[260]; size_t k = strlen(h) / 2; if (k > 260) { Serial.println("ERR long"); return; }
    for (size_t i = 0; i < k; i++) { char d[3] = {h[2 * i], h[2 * i + 1], 0}; b[i] = strtoul(d, nullptr, 16); }
    if (!xfer(b, k)) { Serial.println("ERR busy"); return; }
    Serial.print("OK "); hex(b, k); Serial.println();
  } else if (!strcmp(c, "K") && h) {                 // transmission by code in the radio: microseconds (at most 200000), hex of the command that starts it, hex of a second command 1 ms later
    char *g = strtok(h, "/"), *q = strtok(nullptr, "/"); char *e = strtok(nullptr, "/"); uint32_t us = min<uint32_t>(strtoul(g, nullptr, 0), TX_MAX_US); bool ok = q != nullptr; uint32_t t0 = micros();
    for (char *z : {q, e}) if (ok && z) { uint8_t b[32]; size_t k = min<size_t>(strlen(z) / 2, 32); for (size_t i = 0; i < k; i++) { char d[3] = {z[2 * i], z[2 * i + 1], 0}; b[i] = strtoul(d, nullptr, 16); } ok = xfer(b, k); if (z == q) { t0 = micros(); delayMicroseconds(1000); } }
    uint32_t t1 = micros(); while (ok && micros() - t0 < us) {} 
    uint32_t t = micros(); bool busy = digitalRead(BUSY_); uint8_t off[2] = {0x80, 0}; bool rst = !ready(500) || !xfer(off, 2) || (stat() >> 4 & 7) == 6;   // whatever the code does: standby, else reset
    if (rst) { digitalWrite(RST_, LOW); delay(2); digitalWrite(RST_, HIGH); }
    Serial.printf("OK sent=%d us=%u second=%u busy=%d reset=%d\n", ok, t - t0, t1 - t0, busy, rst);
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
  esp_task_wdt_deinit();  // the sampler keeps core 0 busy
  Serial.setRxBufferSize(2048); Serial.setTxBufferSize(16384); Serial.begin(115200);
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
