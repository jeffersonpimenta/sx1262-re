# State

Goal: find and document undocumented functions of the SX1262 (Wio-SX1262 on a XIAO ESP32-S3), with a HackRF as reference.

## Found from Semtech's public spectral scan patch (static analysis only)
- 386 words of 22 bits, consistent with a CoolRISC 816 core; all 55 branches land inside the patch, loaded at 0x8000.
- The core uses the SPI register addresses as its data space (0x0320, 0x07CD, 0x089B). It also reads 0x08BE, not in the datasheet.

## Hardware
- Pins (board-to-board connector): SCK 7, MISO 8, MOSI 9, NSS 41, RESET 42, BUSY 40, DIO1 39, RF switch 38. TCXO on DIO3, 1.8 V.
- 2026-12-28: SPI was dead because of a bad contact in the board-to-board connector; reseating the module fixed it.
  Sign of it: BUSY and RESET work, MISO is never driven (firmware command `t`, `host/wait_radio.py`).

## Measured
- Version string at 0x0320: `SX1261 V2D 2D02`. Reads of 0x0000 to 0xFFFF are safe (`exp01`): no hang in reset, standby, FSK and LoRa receive.
- Contents are in 0x0000 to 0x0FFF. 0x1000 to 0x3FFF and 0xA000 to 0xFFFF read zero.
- 0x4000 to 0x9FFF reads a constant pattern unless the patch window is open (see below).
- Register read rate at 16 MHz SPI: 93 k/s for 4 bytes, 110 k/s for 1 byte.
- Moving in FSK receive: 0x0819 to 0x081c (random numbers, white, no trace of a tone), 0x08be, 0x08c9, 0x08ca, 0x08f3.
  More in LoRa receive: 0x074a, 0x076e, 0x0771, 0x0795, 0x0796, 0x08bd.
- 0x08be is a fast power reading in FSK, -value/2 dBm. In LoRa receive it was constant in the captures of `exp02`.
- Raw I/Q: not in a register (`exp02`, `exp07`), but on the pins (see below).
- The ripple of 0x08be follows the carrier offset, folded by the read rate (`exp03`, see its output). Origin of the beat unknown.

## I/Q on the pins (`exp10` to `exp15`)
Register 0x0587 is a pin function selector. In FSK receive, value 0x04 gives:
- BUSY: 16 MHz clock. MISO: I while the clock is high, Q while it is low, one bit each, new value every 16 clocks (1 MSa/s).
- Checked with a HackRF carrier at 8 offsets from -220 to +220 kHz: right sign, slope 0.998, image 15 to 23 dB down.
- USE 0x44, NOT 0x04: with bit 6 clear, DIO2 also carries test data, and DIO2 drives the antenna switch. Bit 6 set gives 12 dB (`exp17`).
- MISO is the sign bit of I and Q (channel filter output): quality is the same from -80 to -51 dBm, as for an ideal limiter.
  DIO1 is a lower bit of the same word (`exp18`). The bits between are probably on DIO2 and DIO3 (antenna switch, TCXO supply): not usable here.
- Sample rate follows the bandwidth: 467 kHz 1 MSa/s, 234 500 k, 117 250 k, 58 125 k, 29 62.5 k, 312 800 k, 156 400 k (`exp16`).
- Continuous stream over USB, `SX.stream`: 10 million samples at 1 MSa/s in 10 s without loss (`exp19`). The 16 MHz clock is counted by PCNT.
- QPSK received from it (`exp20`): 62.5 kBd 0.9 % bit errors at -69 dBm, 250 kBd 1.8 %; 49 % with the transmitter off.
- Upper bits switch pins off: bit 4 BUSY, bit 5 DIO1; bits 6 and 7 probably DIO2 and DIO3 (not measured).
- Other values: 7 = 32 MHz clock on MISO with a fast noise-shaped stream on DIO1; 9 = about 35.5 MHz on MISO; 2, 3, 6, 8, a, b = 32 MHz on BUSY.
- SPI is write-only meanwhile, because MISO and BUSY are taken. Writing the old value back restores them.
- The HackRF saw no transmission during the sweep of all 256 values.

## ROM and patch RAM (`exp04` to `exp06`, `host/rom.py`)
- 0x0610 bit 4 opens a window: 0x4000 to 0x7fff shows the ROM (low 16 of the 22 bits of 8192 instructions; the core also reads its
  constants there), 0x8000 to 0x9fff the patch RAM (2048 words, four addresses each).
- Semtech's patch loads and reads back equal; the version string becomes 2D06. Lost at reset.
- The ROM loads 144 register addresses below 0x1000 that are not in the datasheet or in RadioLib.
- The dump is Semtech's code: keep it out of the repository.

## Other registers
- 0x08a0 bits 4 to 7 shift the RSSI scale. 0x08bf and 0x08c0 follow the signal level in steps: gain in use (`exp08`).
- 0x05a0 to 0x05bf: mode sequencer; flips there end reception.

- Own code runs from patch RAM: a changed version routine writes our character (`exp21`, see its output).

- In LoRa receive the same pin mode gives a clock but no moving I/Q (`exp22`).

## Tuning range (`exp23` to `exp26`, passive)
- The synthesizer follows the setting from 48 to 1440 MHz in every 16 MHz step (datasheet: 150 to 960). Test signal: harmonics of the board's own clock,
  which move by exactly the tuning offset (`exp24`). From 1456 MHz the radio leaves receive.
- Reception of OUTSIDE signals below 150 MHz is NOT shown: no FM stereo pilot in 101 channels (best 10.0 dB, false pilots up to 10.4 dB, `exp26`).

## LoRa in software (`exp27`)
- SF7, 125 kHz, from the one bit stream: 0 errors in 1500 symbols down to -89 dBm, 1 at -93 dBm, about 8 % near -100 dBm; 99 % with the transmitter off.

## Transmit (`exp28` to `exp35`; allowed: 915 to 928 MHz, -9 to +6 dBm, bursts up to 0.2 s)
- During a carrier (command 0xD1), writes to 0x088b to 0x088e change the frequency at once: +/-300 kHz steps within 0.2 kHz (`exp28`).
- 100 k writes/s: 50 kHz sine FM with -48 dB distortion and noise. Software LoRa chirps at 125 k/s: 20 of 20 symbols right (`exp29`).
  Limit about 130 k/s, from the Arduino SPI driver. Three bytes (0x088c to 0x088e) also work.
- 0x0883 is the output power, live: the low 5 bits are dB above -9 dBm (measured 8: +8.3, 16: +15.4, 31: +24.8 dB). One dB steps.
  INCIDENT 2026-12-28: `exp31` went above the agreed lowest power for ten slices of 4 ms because this was misread. `SX.fire` now refuses the register.
- Firmware command `T` ends every burst after 0.2 s at most, whatever the host does.

### Polar modulation: PSK and 16QAM from the SX1262 (`exp32` to `exp35`)
- Firmware command `P`: per step the frequency (0x088c to 0x088e), then the power (0x0883), 125 k steps/s. The firmware itself limits power to +6 dBm,
  frequency to 915.4 to 927.2 MHz and time to 0.2 s. Limit test: power code 31 gives the same level as 15.
- Power range used 14.2 dB; a step settles within about 4 us; phase change between strong and weak below 1 degree.
- Received by the HackRF, no equaliser, phase following the receiver's own decisions after 32 known symbols (`exp35`):

| Rate | QPSK | 8PSK | 16QAM |
|---|---|---|---|
| 12.5 kBd | 0 of 768 wrong, EVM 2.2 % | 0 of 768, 1.7 % | 0 of 768, 2.4 % |
| 25 kBd | 0 of 1468, 3.6 % | 0 of 1468, 3.1 % | 0 of 1468, 3.7 % |
| 31.25 kBd | 0 of 1968, 4.6 % | 0 of 1968, 3.8 % | 0 of 1968, 4.8 % |

- 64QAM (`exp42`): 1 of 968 wrong at 12.5 kBd, 1 of 1968 at 25 kBd, 5 of 2468 at 31.25 kBd (EVM 3.0, 4.1, 4.9 %). At 62.5 kBd, two steps per symbol:
  QPSK 0 of 3968, 16QAM 26 of 3968, 64QAM not decodable.
- Control with an unrelated symbol list: 74 to 96 % wrong, as expected by chance.
- The amplitude must be sent one step (8 us) earlier than the frequency, as in the table. Without the shift EVM was 5 to 14 %.
- Receiver trap: the offset between the crystals moved from 3.3 to 3.6 kHz in an hour and left a too narrow search range, which looked like bad modulation.
- The phase walks slowly in long bursts. Without tracking, 16QAM had 26 of 800 wrong (`exp33`). Late register writes add a phase error that stays,
  so the frequency is written first in each step. At 160 k steps/s most writes were late and nothing could be decoded.
- NSS must stay high about 200 ns between two fast writes.

## Live registers explained (`exp36` to `exp38`)
| Register | Meaning | Evidence |
|---|---|---|
| 0x08bd | fast power reading in LoRa receive, -value/2 dBm | same value as 0x08be in FSK for the same tones; 0x08be reads 255 in LoRa |
| 0x076e, 0x0771 | level after the LoRa channel filter, about 1 per dB | rise 9 to 10 for the last 10 dB steps; fall back to the noise value for tones 100 kHz off |
| 0x0795 | live signal to noise ratio, see `exp77` | |
| 0x08c9, 0x08ca (0x08c8 low bits) | calibration word of the synthesizer, set at each entry to receive | fixed during receive, repeats per frequency (25 frequencies, 5 shuffled rounds), drifts slowly, ignores the signal |
| 0x08f3 | unknown; 0 to 5, changes on every read in receive, 0 in standby | does not follow the signal |

- Refuted: 0x08f3 as the divider modulator with mean = frac(f / 32 MHz) + 1. Predicted before the run; measured mean 1.57 to 1.76 at all 16 frequencies,
  correlation with the fraction -0.24.
- GetDeviceErrors sometimes returned bits that are not in the datasheet (0x3000, 0x4000, 0xff00). Cause: SPI clock of 16 MHz, see below.

## Receive gain control (`exp39` to `exp41`)
FSK receive, gain in use read from 0x08bf/0x08c0 with a strong tone and with none. None of these registers is in the datasheet or in RadioLib.

| Register | Reset | Effect |
|---|---|---|
| 0x089f, 3 bits | 07 | 7 automatic; 0 to 3 gain fixed at the minimum; 4 to 6 fixed at the maximum |
| 0x089c, 5 bits | 01 | 1 automatic; 2 automatic with a lower target; 0 and 0x10 up fixed at the maximum; 3 and above fixed at the minimum |
| 0x089b bit 1 | 0 | holds 0x08c0 at 28 while 0x08bf still follows the signal |
| 0x089d, 0x089e | 53, 06 | shift the power reading; 0x089d bit 7 and 0x089e bits 2 and 3 also move the gain |
| 0x08a0 bit 7 | 0 | lower gain, automatic |

- 0x08be is not corrected for a fixed gain: it runs into 0 or 255.
- No second bit: DIO1 goes through about four periods over the range of the tone and adds at most 0.07 bit per sample at any gain, against up to 0.99 bit from MISO.
  Lower gain only makes the I/Q noisier. The stream stays at one bit per component.
- Software LoRa SF10, 125 kHz: 0 errors in 186 symbols at -71, -90 and -99 dBm, 53 % at -103 dBm, 100 % with the transmitter off (`exp27`).
- Never send unknown SPI commands blindly: one of them could write one-time memory.

## LoRa receiver state (`exp44` to `exp48`)
Method: the radio sends one packet at -9 dBm, the HackRF records it and plays it back to the same radio (`exp47`). It is received with the right payload at 0, +5, -5 and +15 kHz.

| Register | Meaning | Evidence |
|---|---|---|
| 0x0773 | receiver state: 1 search, 2 preamble, 3 sync word, 5 header and payload | one packet: 2 for 7.3 ms, 3 for 2.0 ms, 5 for 39.3 ms, then 1; the packet lasts 51.8 ms |
| 0x074d:0x074e | counter of preamble detections that did not end in the right sync word, 16 bits | wrong sync word: +47 for 24 packets, twice; right one: +0 and +1; also counts endless up-chirps, not a tone, down-chirps or noise |
| 0x0709, 0x0707 | flags that change with packets, meaning unknown | 0x0709 holds 64 or 0 for tens of ms |
| 0x0771 | level after the channel filter, held high during the payload | about 102 against 70 |

- ResetStats, standby and writing do not clear the counter. It rises by two per packet with a wrong sync word; one had been predicted. Probably the preamble is found again.

- 0x0795 is the signal to noise ratio live, signed, in quarters of a dB (`exp76`, `exp77`). During the payload it agrees with SnrPkt within 0.9 dB at nine levels from
  -7 to +12 dB (mean +0.5). During preamble and sync word it reads up to 9 dB too low. It moves only once a preamble is found; with noise, a tone or another spreading factor it stays near -12 dB.
- Refuted: 0x074d:0x074e as frequency error. A first run in rising order of offset looked linear, only because time passed; shuffled, the correlation is 0.004.

## FSK receiver (`exp49` to `exp52`)
| Register | Meaning | Evidence |
|---|---|---|
| 0x058b | interrupt flags, low byte | 4, 12, 14 during a packet: preamble, then sync word, then packet done |
| 0x0803 | byte counter of the packet | 0 to 64, one step each 0.16 ms (8 bits at 50 kb/s) |

- Continuous receive (SetRx 0xffffff) takes one or two packets, then misses nearly all others although the status says receive (2 of 43, one more after 0.3 s).
  Clearing interrupts, reading the buffer or a second SetRx do not help (6 of 64). Leaving receive after each packet does: standby crystal or synthesizer, then SetRx,
  63 of 64; standby RC 62 of 64. LoRa continuous receive takes 17 of 17.

### Fix without leaving receive (`exp55` to `exp59`)
- After each packet write 0x089f = 0, then 7 (gain control off and on). Packets of 12.5 ms, two rounds each, payload checked:

| Gap | nothing | 0x089f = 0, 7 | restart receive |
|---|---|---|---|
| 11 ms | 3 and 2 of 51 | 51 and 51 | 51 and 51 |
| 4 ms | 3 and 1 of 73 | 73 and 72 | 72 and 72 |
| 2 ms | 1 and 2 of 83 | 80 and 82 | 82 and 83 |

- So the gain control has to be woken after a packet. Flipping and restoring bits of 0x0899, 0x089c or 0x089e works too (10 of 10 each; control 3 of 60).
- With the gain fixed (0x089f = 0 or 4) no FSK packet is received at all: packet detection seems to need the automatic gain control.
- 0x06be bit 6: 16 of 60 against 3 of 60, p = 0.001, just missing the limit set before the run. Not claimed. One flip between 0x06b0 and 0x06bf stops reception until the
  next setup; which one is not known.

## Raw converter bits on a pin (`exp60` to `exp63`)
Register 0x0587 = 0x47 in receive (FSK, and the same activity in LoRa): MISO is a 32 MHz clock and DIO1 the one bit output of the sigma-delta converter.
- Noise is shaped as expected: -89 dB/Hz below 2 MHz, -74 dB/Hz at 5 to 15 MHz.
- The signal is real, at an intermediate frequency of 250 kHz: a tone at offset d appears at |d - 3.5 + 250| kHz. Predicted before the run, right for 11 of 12 tones
  from -600 to +500 kHz; the one at +500 kHz was below the noise peaks.
- It is before the channel filter, so it covers more than the channel, and it is not limited to one bit after filtering.
- Fix the gain at the maximum (0x089f = 4; 0x08ac = 0x96 for more), or the automatic gain hides signals inside the channel.
- A strong tone was 27 dB above the noise in a bin of about 1.7 kHz, with an amplitude of 0.02 of a possible 0.5. The level follows dB by dB only while above the noise (top 15 dB tested).
- Read DIO1 in the high half of the clock. BUSY is active 2 % of the time in this mode and adds nothing (24.0 against 24.1 dB). Where the Q branch comes out is unknown.
- In LoRa receive no value from 0x40 to 0x4f gives I/Q. BUSY at 0x41 and 0x4f is the normal BUSY (`exp66`).

### 8 ms in one piece, and it is linear (`exp64`, `exp65`)
- Firmware command `A`: the SPI3 unit of the ESP32-S3 as a slave, clocked by the radio at 32 MHz, writes 261632 bits (8.18 ms) by DMA. One lost bit would turn the phase
  of the test tone by 3.9 degrees for good; the residue is 1.9 degrees rms (SPI mode 1). `python host/iq.py adc` gives it as complex samples at 1 MSa/s.
- Two tones 20 dB apart. Written before the run: one bit I/Q makes a false line at 2 f1 - f2 as strong as the weak tone, the converter does not.

| Against the strong tone | weak tone (sent -20 dB) | false line | empty place |
|---|---|---|---|
| one bit I/Q | -25.7 dB | -25.6 dB | -47.6 dB |
| converter | -19.6 dB | -35.3 dB | -36.6 dB |

- Level sweep: 5 dB steps give 3.0 to 5.3 dB from -35 to 0 dB, 31 dB in total for 35 dB sent.
- The noise is higher than in the one bit stream: use the one bit stream for weak signals, the converter for strong ones side by side.

### Continuous linear I/Q (`exp67`)
- Firmware command `L`: circular DMA of the 32 Mbit/s, a table based filter to 4 MSa/s, then a 128 tap complex filter to 250 kSa/s, on the second core. `python host/iq.py lin`.
- 8 bit components: 10 s, 2.5 million samples, nothing lost, processor load 86 % (needs -O2; with -Os 99 %). 16 bit components lose about a quarter over USB.
- One lost sample would turn the phase of the test tone by about 52 degrees; the largest step between 2 ms blocks was 10 degrees.
- Two tones sent 20 dB apart: measured 20.1 dB apart, false line at 2 f1 - f2 42 dB below the strong tone (one bit I/Q: 25.6 dB below).

### Linear or one bit? (`exp68`)
Same LoRa symbols (SF7), same demodulator, about 720 symbols each. The one bit stream is about 20 dB more sensitive; the linear one is for strong signals side by side.

| Level | one bit wrong | linear wrong |
|---|---|---|
| 0 dB | 0 % | 0 % |
| -10 dB | 0 % | 16.5 % |
| -20 dB | 0 % | 90 % |
| -30 dB | 4.0 % | 99 % (chance) |

The noise of the converter stream does not depend on the receiver gain. Its origin is unknown.

## Receive gain has a fourth level (`exp69` to `exp73`)
- Only the low two bits of 0x08ac set the gain: 0x94 (default) gives gain code 76 in 0x08c0, 0x95 92, 0x96 (documented as boosted) 108, 0x97 124.
- LoRa packets received near the limit, antenna isolated so that the noise of the chip counts, about 49 packets for each value:

| Level | 0x94 | 0x95 | 0x96 | 0x97 |
|---|---|---|---|---|
| -3 dB | 51 % | 84 % | 88 % | 88 % |
| -4.5 dB | 0 % | 23 % | 47 % | 66 % |
| -6 dB | 0 % | 0 % | 0 % | 8 % |

- Confirmed with a rule fixed before the run (`exp73`, level -5 dB, random order in pairs): 0x97 received 280 of 410 packets, 0x96 162 of 410, p = 8e-17.
- In dB (`exp74`, 8 levels, 35 packets each): 0x96 is 2.2 +/- 0.2 dB better than 0x94, 0x97 is 0.4 +/- 0.2 dB better than 0x96. The percentages differ so much
  because the curve is steep near the limit.
- With the antenna connected the noise from outside hides the difference here (`exp70`). No loss was found with strong packets or with a strong tone 500 kHz away (`exp75`, about 25 packets each).

## Noise on this board (`exp71`)
- Antenna isolated (pin 38 low): -114.5 dBm in 234 kHz, 6 dB above thermal. Antenna connected: about -97 dBm at 860 to 960 MHz. So the noise comes in through the antenna,
  from the surroundings (PC, USB or the board itself; not separated).
- Fast SPI traffic at 8 MHz during receive raises the noise at multiples of 8 MHz (864, 872 ... 960 MHz) by up to about 20 dB. Do not read registers while listening for weak signals there.

## Fast scan: retuning during receive (`exp78` to `exp80`)
- Writing 0x088b to 0x088e during FSK receive retunes the receiver at once. A tone at a random place in 903 to 927 MHz was found in 10 of 10 sweeps, with the level of a
  proper SetRx within 1 dB, up to 11 MHz from the frequency at which receive was entered (farther: see below).
- Firmware command `W`: 131 steps of 200 kHz (26 MHz) in 7.7 ms with 10 us settling, tone right in 12 of 12, level within 1 dB. `python host/iq.py scan`.
- The SPI traffic makes lines at multiples of its clock; they move with the clock as predicted. The tool sweeps with 16 and 11.43 MHz and takes the lower reading,
  which leaves only common multiples (every 80 MHz).

### Range, and the band divider 0x08dd (`exp81` to `exp83`)
- Receive entered anywhere from 700 to 1350 MHz can be retuned to 917.3 MHz by the frequency word alone, tone within 1 dB of a proper entry. From 430, 500 and 600 MHz not at all.
- Reason: 0x08dd, set by the chip on entry: 0x12 up to 316 MHz, 0x09 up to 632 MHz, 0x00 above. Two fields of 3 bits with the same value, division by 2 to that power.
- Written before the run: entered at 500 MHz, 0x08dd = 0 makes the jump to 917.3 MHz work. True for 440, 500 and 600 MHz (tone -69 dBm, like a proper entry). With only one of
  the two fields changed there is no reception. The way down (entered high, received at 433 MHz) is not tested on the air.
- 0x0811 to 0x0817 change at 905.5, 916.3 and 932.3 MHz; 0x08d6 near 400 MHz: 0x74 below, 0x70 above. Meaning unknown.

## Frequency jump inside a LoRa packet (`exp84`, `exp85`)
The HackRF plays the recorded packet with a carrier jump of +400 kHz in the payload. The receiver follows by writing 0x088b to 0x088e, timed from the moment 0x0773 becomes 5.
- Controls: no jump and none written 123 of 123 right; jump on one side only 0 of 123, both ways.
- Written 20.7 to 22.3 ms into the payload: 212 of 212 packets right. From 23.5 ms on: 1 of 243. The useful window is about 2 ms, two symbols of SF7, wide enough for control
  from a PC over USB (a write takes about 1.4 ms there).
- Transmit side (`exp86`): the same write during a packet sent by the SX1262 moves it from 920.0 to 920.4 MHz (24.6 and 27.6 ms on air, level equal within 0.4 dB).
- Both ends (`exp87`): that packet, recorded and played back by the HackRF, is received with the matching jump: 65 of 72 with the right payload when written 8 to 12 ms after
  the start of the payload; 0 of 84 without the jump.
- Many jumps (`exp88`): one packet of 52 ms sent over 8 channels of 200 kHz, 10 jumps about 4 ms apart, all seen by the HackRF in the order asked.
  Nothing new outside the channels within 1.5 MHz (8.3 dB over noise, without jumps 8.8 dB).
- Receiving many jumps (`exp89`, firmware command `H`, jumps timed from 0x0773 = 5; the HackRF moves the recorded packet over 8 channels of 200 kHz):

| Jump every | jumps in the packet | right | receiver with another order of channels |
|---|---|---|---|
| 8 ms | 4 | 55 of 55 | 0 of 13 |
| 4 ms | 8 | 55 of 55 | 0 of 15 |
| 2.048 ms | 16 | 54 of 55 | 0 of 19 |
| 1.024 ms (each symbol) | 32 | 41 of 55 | 0 of 21 |

- With the timing tuned (`exp90`) a jump at every symbol works too: 125 of 126 right for shifts of -0.3 to +0.1 ms. The 41 of 55 above were taken at -0.47 ms, near the edge
  (-0.5 ms: 22 of 42, +0.3 ms: 5 of 42).
- At a jump every 4 ms the timing may be off by -1.6 to +0.8 ms, but there is a real weak spot between -0.1 and +0.2 ms (down to 16 of 28, in several separate runs),
  while -0.6 to -0.4 and +0.3 to +0.6 ms give 195 of 196. Reason unknown.
- Reception tested with SF7, 125 kHz, one radio on both ends. Two radios with different crystals are not tested.

## LoRa parameters outside the datasheet (`exp91` to `exp93`)
Packets of the SX1262 at -9 dBm, measured by the HackRF.

| Setting | On the air | Use |
|---|---|---|
| SF1 to SF4 | short bursts of nearly pure carrier (2 to 9 kHz wide) | none |
| SF13, SF14, SF15 | chirps repeating every 0.13, 0.26, 0.51 ms at 500 kHz, the symbol times of SF6, SF7, SF8 | no extra range; refuted as true SF13 (half the slope of SF12 was predicted) |
| bandwidth code 7, transmit | 500 kHz wide in the symbol time of 250 kHz (SF9: 2.05 ms, 243.8 MHz/s) | not received by SF9 or SF10 with codes 5, 6 or 7 |
| bandwidth code 7, receive | the same as code 5 (250 kHz): 8 of 8 packets of code 5 received | none |
| bandwidth codes 11 to 15 | about 40 kHz wide, longer than 150 ms at SF7 (cut by the timeout) | not examined |

## Coding rates (`exp94`, `exp95`)
- Value 0 (not in the datasheet table 13-49, but known: RadioLib offers it as coding rate 4/4): no redundancy. 32 bytes at SF7 take 61.9 ms instead of 72.2 ms with 4/5, 14 % less, and are received
  by the same chip with the right payload and CRC. Values 8 and 9 are sent, but always end in a CRC error.
- Values 5, 6 and 7 are the long interleaver, documented in the newer datasheet and in RadioLib. Measured here: packets right after a block of symbols in the payload was replaced by noise,
  9 random places each:

| Noise burst, symbols | 0 | 1 | 2 | 3 | 4 | 6 |
|---|---|---|---|---|---|---|
| 0 (none) | 9 | 4 | 0 | 0 | 0 | 0 |
| 1 (4/5) | 9 | 9 | 4 | 0 | 0 | 0 |
| 5 (4/5 long) | 9 | 9 | 8 | 8 | 8 | 8 |
| 2 (4/6) | 9 | 9 | 9 | 2 | 4 | 0 |
| 6 (4/6 long) | 9 | 9 | 9 | 9 | 7 | 9 |
| 4 (4/8) | 9 | 9 | 9 | 9 | 6 | 2 |
| 7 (4/8 long) | 9 | 9 | 9 | 9 | 9 | 9 |

## LoRa state and live SNR at other settings (`exp96`)
16 bytes, packets of the radio itself played back by the HackRF. Durations from one capture each.

| Setting | packets | SnrPkt | 0x0795 in the payload | 0x0773 = 2 | 0x0773 = 3 |
|---|---|---|---|---|---|
| SF7, 250 kHz | 35 | -1.0 dB | -0.5 dB | 3.8 ms (7.4 symbols) | 1.0 ms (2.0) |
| SF9, 250 kHz | 18 | -1.1 dB | -0.8 dB | 14.2 ms (6.9) | 4.0 ms (2.0) |
| SF9, 500 kHz | 29 | -7.0 dB | -6.5 dB | 7.7 ms (7.5) | 2.0 ms (2.0) |
| SF10, 500 kHz | 18 | -7.0 dB | -6.5 dB | 15.6 ms (7.6) | 4.0 ms (2.0) |
| SF5, 125 kHz | 6 | 0.9 dB | 1.2 dB | not caught | not caught |

Both registers keep their meaning at SF7 to SF10. SF5 received few packets with a preamble of 8 symbols; reason not examined.

## Frequency error scale and packet level (`exp97`, `exp98`)
- 0x076b (low 4 bits), 0x076c, 0x076d is the known LoRa frequency error, 20 bits signed. One count is bandwidth / 2^20 Hz. Measured against offsets set by the HackRF, about 34 packets
  each: 0.119299, 0.238463 and 0.476690 Hz at 125, 250 and 500 kHz, within 0.08 % of that rule. The factor in RadioLib (1.55 * bandwidth in kHz / 1600) is 1.6 % larger, 160 Hz at 10 kHz.
  A negative count means the transmitter is higher than the receiver.
- 0x076f is the level of the last packet, the same number as RssiPkt: RssiPkt = value - 173 dBm at 125 and 250 kHz, value - 170 at 500 kHz, no deviation in 102 packets.
- 0x0772 follows it within 0.4 to 0.9 dB rms. 0x0770 follows the level in half steps or less; meaning unknown.
- 0x076e and 0x0771 depend on the level and on the sign of the offset (`exp97`: up to 28 counts lower with the transmitter above the receiver). Reason unknown.

## When the frequency error and the level are ready (`exp99`, `exp100`)
Two kinds of packets in turn (-8 and +8 kHz, 10 dB apart), SF7, 125 kHz, 204 packets:
- 0x076b changes to the new packet 8.7 ms (8.3 to 9.2) after 0x0773 becomes 5, about 8 symbols, the length of the header. It is available long before the packet ends.
- It then stays fixed: a drift of +/-600 Hz over the payload does not move it (`exp99`).
- 0x076f changes only when the packet is over (state back to 1).

## Received header during the packet (`exp101`)
Seven kinds of packets (length 20, 27, 33; coding rate 1, 2, 4; with and without CRC), registers read 11 ms after the start of the payload, 14 snapshots each (3 for one kind).
- 0x0774 = payload length from the header, in all seven kinds. The receiver itself was set to 255.
- 0x0749 bits 4 to 6 = coding rate of the packet. 0x076b bit 4 = CRC present (30 with, 20 without).
- 0x0788, 0x0789, 0x078e to 0x0790 also differ between the kinds; meaning not examined. 0x0758 rises in the order of the test, not with the header.

## Using the processor of the radio itself (`exp102` to `exp108`, assembler `host/asm816.py`)
Yes, it can be used, also in the background of a normal receiver. Everything is in RAM and lost at reset; the test code contains no word copied from Semtech's patch as a block,
only the instruction coding was learned from it.
- Commands of our own (`exp102`, `exp103`): the ROM (0x0035) looks up opcode & 0x1f in a table; 0x19 to 0x1c lead to the patch RAM at 0x8006, 0x800c, 0x8012, 0x8018. So the SPI
  commands 0xD9 (no parameters allowed), 0x9A, 0x9B and 0x9C run our code, in standby and in receive. 0xD9 is not needed first. Parameters arrive at 0x009a. Return 2 in r3:r2.
  With other top bits (0xBC, 0xDC, 0xFC tested) the code does not run.
- 0x8000 to 0x8004, also filled in Semtech's patch, were never called in standby, receive, timeout, CAD and FS.
- Speed (`exp104`): one instruction per clock, 16 MHz in receive and with the crystal, about 13 MHz in standby RC. A loop copies 256 values of a register to RAM at 4 M/s by instruction
  count (SPI: 0.11 M/s). In FSK 0x08be changed only every 4 to 15 of these samples in the part looked at.
- A program that does not return (`exp105`): BUSY stays high, but register reads and writes over SPI still work (0 errors in 500 each). The modem goes on by itself, the program saw
  every state change of 0x0773, packets 83.69 ms apart (sent every 83.7 ms). But the ROM handles no events meanwhile: 1 or 2 packets counted instead of 23, no timeout on DIO1. Interrupts are already
  on in a handler (status 0x21) and turning them on changes nothing, since the interrupt routine only clears flags; the main loop does the work.
- Background (`exp107`): the main loop (0x1c99) calls the routine whose address is in RAM 0x0093:0x0094 at each event: 0x1492 in LoRa receive, 0x1422 in FSK receive, 0 in standby.
  With our routine there, which logs and then jumps to 0x1492, BUSY is free and reception stays the same: 23 or 24 packets in 2 s, with and without, in 12 pairs of runs (equal in 11, one less in 1).
  It runs 3 times for each packet: preamble (state 2), header (state 5), end (state 1). The host set the pointer through command 0x9A, so that it cannot change half way.
  Tested only for LoRa receive; whether the ROM rewrites the pointer in other modes was not examined.
- 0x0330 to 0x04ff keeps written values; 0x0400 to 0x04ff is the packet buffer. The stack ends at 0x0320. The ROM uses 0x0380, 0x0385 and 0x0388 for transmission (see `exp124`): do not write 0x0380 to 0x03ff. 0x0340 to 0x036f gave no trouble.
- The accumulator is also written by moves, loads, arithmetic, compares and pops with another destination (`exp108`). `ip` holds the return address.

## Transmitting from code inside the radio (`exp109` to `exp113`; 924 MHz, -9 dBm)
- Firmware command `K` starts a transmission and a program, and after the given time (at most 0.2 s) sends standby or, if BUSY is high or it still transmits, resets the radio.
- Frequency (`exp109`): our loop changes the carrier up to 2 million times per second (SPI: 0.13 M). A change counts only when 0x088e is written; 0x088d alone does nothing. The synthesizer follows a square
  wave of +/-29 kHz with 1.2 dB at 50 kHz, -0.3 dB at 100, -4.8 dB at 200, -11.8 dB at 400, about -17 dB at 800 kHz: useful to roughly 150 kHz.
- Event routine in RAM 0x0093:0x0094 (`exp110`): FSK receive 0x1422, LoRa receive 0x1492, CAD 0x1557, FSK transmit 0x1a10, LoRa transmit 0x1a69, 0 after a transmission.
- ROM commands can be called from our code: parameters to 0x009a, opcode & 0x1f in r3, call 0x0035 (tested for SetTx and SetRx).
- A repeater inside the radio (`exp111`, `exp112`): receive, change the first byte, transmit, receive again, with no SPI command. The HackRF recorded the 52 ms answer; played back to the radio it was
  received 11 times without error with the changed byte. In every armed run it made the 5 answers that the counter allowed. Pin 38 of the board can stay on: same level within 0.3 dB.
  It does not look at the CRC result; `exp120` does.
- Time from RxDone to the start of the answer (`exp113`): oscillator time of SetDio3AsTcxoCtrl + 0.37 ms: 5.33 ms at 5 ms, 1.38 at 1 ms, 0.87 at 0.5 ms. At 0.125 ms the oscillator often fails to start (error 0x0020).
  The end of the packet is taken from a calculated length of 51.456 ms.
- Power (`exp114`, `exp115`): switching 0x0883 between the codes 6 and 12 from inside follows with -1.2 dB at 200 kHz, -5.4 dB at 400 and -14 dB at 800 kHz, and settles in about 3 us.
  The steps are not even: codes 0 to 1 1.7 dB, 5 to 6 0.5 dB, 0 to 6 7.1 dB, 6 to 12 4.5 dB. Each switch disturbs the phase for about 1 us (0.15 rad).

## Repeater that drops packets with a CRC error (`exp120` to `exp126`; 924 MHz, -9 dBm)
- When the event routine for "packet done" (state 1) returns, the flags at 0x058b do not yet show this packet, only the one before (`exp121`, `exp122`). The ROM routine collects new flags in RAM 0x0099 (low byte)
  and 0x0098; the main loop (0x1c99) copies them to 0x0589/0x0588 afterwards. So: call 0x1492, then read bit 6 of 0x0099 (`exp123`: comparison of 1024 addresses over good and bad packets, then the ROM code).
- `exp120`, 3 rounds: good packets 5 answers of 5 allowed; bad packets 0 answers to 36; bad packets with the check off 5 of 5 (control); good and bad mixed: exactly the good ones.
- Clearing bits 1 and 6 of 0x0099 at this point hides the bad packet from the host: neither RxDone nor CRC error appears. The counters of GetStats still count it.
- In continuous receive each packet lies behind the one before in the buffer; only a transmission brought the pointer back to 0. RAM 0x02a9 holds the start (`exp125`). Without care the repeater sent the old, damaged packet with a
  new, valid CRC. SetRx from inside does not bring the pointer back. Calling SetBufferBaseAddress (index 0x0f) from inside with this start does it right: 4 of 4 recorded answers had the right payload, 0 of 4 without (`exp126`).
- **Danger:** a log that our code wrote to 0x0380 to 0x0385 broke transmission: timeouts, and once the radio transmitted for more than 1.2 s although SetTx had a timeout of 100 ms (-9 dBm, 924 MHz; over the project limit of 0.2 s).
  The log is now at 0x0350, and `exp120` and `exp124` stop the radio after 0.15 s of transmission. `exp105`, `exp107`, `exp117`, `exp121`, `exp122` still log at 0x0380: receive only, do not combine them with transmission.
- Not tested: other spreading factors, longer packets, packets that wrap around the end of the buffer.

## Curing the deaf FSK receiver from inside, and own interrupts (`exp116` to `exp119`)
- A routine at the event pointer writes 0x089f = 0, waits 30 us, writes 7 at the end of each packet. Continuous FSK receive then takes 32 to 35 of about 34 packets in 1.5 s, against 1 without it
  and 1 with a routine that does everything but the cure (5 runs each). No SPI command is needed. CRC errors: 0.
- An FSK packet makes three events: preamble, sync word, end. A cure at every event destroys the packets. The end is recognised by the flags for preamble and sync word being set already; the routine clears
  them, so the host does not see these two. The byte counter 0x0803 does not serve, it stays at 64.
- 0x058b holds the interrupt flags (low byte); writing ones clears them. Writing ones to 0x0589 sets them (`exp118`). From inside this raises DIO1 when the mask allows it (`exp119`): code in the radio can
  call the host. Bits 0 and 7 tested.

## SPI clock: use 8 MHz for commands (`exp53`, `exp54`)
- At 16 MHz about 40 % of the GetIrqStatus replies are wrong while packets arrive (stale bytes 0x0300 or 0xff00). At 8 and 4 MHz: 0 of 7500.
- Register reads are right at 16 MHz: 0 errors in 4000 reads of 8 known bytes.
- `exp47` to `exp52` were first run at 16 MHz and repeated at 8 MHz where they count packets (`exp47`, `exp51`, `exp52`); the conclusions stayed.

## Tool: `host/iq.py`
- `rx` records I/Q to a complex float32 file at 62.5 k to 1 MSa/s; `tx` sends such a file (at most 0.2 s, 915.2 to 927.8 MHz, +6 dBm).
- Checked on the air (`exp43`): a tone appears at the right offset at all seven rates; a sent two tone signal has levels 4.0 dB apart (asked 4.4)
  and the strongest unwanted line within 100 kHz is 23 dB below.

## Open problems
- Never open the probe's serial port while another experiment runs: it hung the HackRF once.

## Next
1. Lower the unwanted lines of `iq.py tx`. 2. Function of 0x08f3, 0x0796, 0x0707, 0x0709.
3. Better demodulation of one bit samples. 4. Faster steps (DMA) for wider modulation.

## Paused on 2026-12-28 at the user's request
Board still runs the probe firmware; Meshtastic is not restored. Last experiment: `exp126`. Next candidates: the repeater with other lengths and spreading factors, and a transmit limit inside the radio; FSK counterpart of the live header; hop down to 433 MHz in receive;
0x0788 to 0x0790; bandwidth codes 11 to 15; the weak spot of hopping reception (`exp90`); poor reception of SF5 (`exp96`).
