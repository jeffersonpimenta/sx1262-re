# Undocumented SX1262 registers

Found on one chip (version string `SX1261 V2D 2D02`) on a Seeed Wio-SX1262. "Checked" means a test that could have failed; the experiment number is in brackets
(`host/expNN_*.py`, results in [STATE.md](STATE.md)). Registers that are in the datasheet or in RadioLib are left out unless a new use was found; what was public before is listed below.
All settings are lost at reset. Read registers at up to 16 MHz SPI clock, but commands at 8 MHz.

## Public before this work
Checked on 2026-12-28 in RadioLib (master), the datasheet and a GitHub code search for eight of the addresses. "Not found" there does not prove that nobody knew.
- [antirez/sx1262-adsb](https://github.com/antirez/sx1262-adsb) (November 2026) reads 0x08be as fast signal strength, runs its own code in the patch RAM (a modified spectral scan
  patch of Semtech) and tunes to 1090 MHz. Found here independently, but later.
- RadioLib names 0x0587 `TX_BITBANG_ENABLE_0`, 0x0610 `PATCH_UPDATE_ENABLE`, 0x0803 `RX_ADDR_PTR`, 0x089b `RSSI_AVG_WINDOW`, 0x08ac `RX_GAIN`, 0x088b `RF_FREQUENCY_0`.
  Not found there: the receive use of 0x0587 (I/Q and converter bits), the ROM behind 0x0610, the fourth level of 0x08ac, and frequency writes during receive or transmit.
- No mention found: 0x0707, 0x0709, 0x074d, 0x076e, 0x0771, 0x0773, 0x0795, 0x058b, 0x0883, 0x0899, 0x089c to 0x08a0, 0x08bd, 0x08bf, 0x08c0, 0x08c8 to 0x08ca, 0x08dd.
  Only 0x0773, 0x0795, 0x089f, 0x08dd, 0x0883 and 0x074d of these were searched on GitHub, the others in RadioLib and the datasheet only.

## Receive
| Register | Meaning | Status |
|---|---|---|
| 0x0587 | pin function selector. 0x44: 16 MHz clock on BUSY, sign of I (clock high) and Q (low) on MISO, FSK only. 0x47: 32 MHz clock on MISO, raw sigma-delta bits on DIO1, 250 kHz intermediate frequency. Keep bit 6 set, or DIO2 moves the antenna switch | checked (15, 19, 20, 62, 65, 67) |
| 0x08ac | receive gain; only bits 0 and 1 count. 0 default, 2 the documented boosted mode, 3 a higher level worth 0.4 +/- 0.2 dB more | checked (69, 73, 74, 75) |
| 0x089f | gain control: 7 automatic, 0 to 3 fixed minimum, 4 to 6 fixed maximum. Writing 0, then 7 after a packet keeps FSK continuous receive alive | checked (40, 59) |
| 0x089c | gain control: 1 automatic, 2 automatic with a lower target, other values fixed | checked (40) |
| 0x08bf, 0x08c0 | gain in use | checked (40, 69) |
| 0x08be | fast power reading in FSK, -value/2 dBm, about 110 k reads per second | checked (3, 36) |
| 0x08bd | the same in LoRa | checked (36) |
| 0x088b to 0x088e | frequency word; also retunes at once during receive, within the range of one setting of 0x08dd, and inside a LoRa packet in both directions | checked (78, 79, 81, 86, 89) |
| 0x08dd | band divider, two equal 3 bit fields: 0x12 up to 316 MHz, 0x09 up to 632, 0x00 above | checked (82, 83) |
| 0x08a0 | bits 4 to 7 shift the power scale, bit 7 lowers the gain | seen (8, 39) |
| 0x089b bit 1, 0x089d, 0x089e, 0x0899 bit 7 | further gain control bits | seen (39, 57) |
| 0x08c8 to 0x08ca | calibration word of the synthesizer, renewed at each entry to receive | checked (37) |

## LoRa modem
| Register | Meaning | Status |
|---|---|---|
| 0x0773 | receiver state: 1 search, 2 preamble, 3 sync word, 5 header and payload | checked (48) |
| 0x074d:0x074e | counter of preambles without the right sync word | checked (46, 48) |
| 0x076e, 0x0771 | level after the channel filter, about 1 per dB | seen (36, 48) |
| 0x076b to 0x076d | frequency error (known); one count is bandwidth / 2^20 Hz | checked (98) |
| 0x076f | level of the last packet: RssiPkt + 173 (125, 250 kHz) or + 170 (500 kHz) | checked (98) |
| 0x0774 | payload length from the received header, readable during the packet | checked (101) |
| 0x0795 | signal to noise ratio live, signed, 1/4 dB; valid during the payload | checked (77) |
| 0x0707, 0x0709, 0x0796 | change with the signal, meaning unknown | open |

## FSK modem
| Register | Meaning | Status |
|---|---|---|
| 0x058b | interrupt flags, low byte; writing ones clears them | checked (118) |
| 0x0589 | writing ones sets interrupt flags, also from code inside the radio; raises DIO1 if the mask allows it | checked (118, 119) |
| RAM 0x0099, 0x0098 | interrupt flags (low, high byte) collected by the ROM routine of an event, copied to 0x0589/0x0588 after it; bit 6 of 0x0099 = CRC error of the packet just received | checked in LoRa (120, 123) |
| RAM 0x02a9 | start of the last LoRa packet in the buffer | checked (125, 126) |
| RAM 0x0380 to 0x0388 | used by the ROM for transmission; writing here can make a transmission endless | seen (124) |
| 0x0803 | byte counter of the packet (RadioLib: receive address pointer) | seen (50) |

## Transmit
| Register | Meaning | Status |
|---|---|---|
| 0x088b to 0x088e | frequency word; takes effect at once during a carrier (the registers are known, this use is not documented) | checked (28, 29, 34) |
| 0x0883 | output power, at once. Low 5 bits: dB above -9 dBm. **Can raise the output to the maximum of the chip** | checked (31, 32) |

Both together give polar modulation: QPSK, 8PSK, 16QAM and 64QAM (33, 35, 42).

## Memory
| Register | Meaning | Status |
|---|---|---|
| 0x0610 bit 4 | shows the ROM at 0x4000 to 0x7fff (16 of 22 bits of each instruction) and the patch RAM at 0x8000, four addresses for each word | checked (4, 5, 21) |
| 0x0093:0x0094 | address (high byte first) of the ROM routine called at each event; own code can be put in between | checked in LoRa receive and transmit (107, 110, 112) and FSK receive (116) |
| 0x009a | parameters of the current command | checked (102) |
| 0x0400 to 0x04ff | packet buffer | seen (105) |
| 0x8006, 0x800c, 0x8012, 0x8018 | patch RAM: code run by the commands 0xD9, 0x9A, 0x9B, 0x9C | checked (102, 103) |

## Tested and wrong
- 0x08be to 0x08c1 as I/Q samples: only power and gain.
- 0x08f3 as the divider modulator (38).
- 0x074d as frequency error (45).
- DIO1 at 0x0587 = 0x44 as a useful second bit (41).
- BUSY at 0x41 and 0x4f as a demodulator signal: it is the normal BUSY (66).
- SF13 to SF15 as larger spreading factors (92). Bandwidth code 7 as a usable new bandwidth (93).
