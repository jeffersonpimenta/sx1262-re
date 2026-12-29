# sx1262-re

Undocumented functions of the Semtech SX1262, found on a Seeed Wio-SX1262 with a XIAO ESP32-S3 and checked with a HackRF One.

## What works
- **Live I/Q from the radio.** In FSK receive, writing `0x44` to register `0x0587` turns BUSY into a 16 MHz clock and MISO into I (clock high) and Q (clock low),
  one bit each, at up to 1 MSa/s. The firmware streams it over USB without loss. SPI cannot be read meanwhile; writing the old value restores it.
- **Raw converter bits.** `0x0587` = `0x47` puts the 32 Mbit/s sigma-delta output on DIO1 with its clock on MISO: a linear receiver at 250 kHz intermediate frequency. The firmware filters it to 250 kSa/s I/Q and streams it without loss.
- **Software receivers on the one bit stream:** QPSK, which the chip cannot demodulate, and LoRa symbols.
- **Frequency modulation through registers.** During a carrier, writes to `0x088b` to `0x088e` change the frequency at once.
- **Output power register** `0x0883`: the low 5 bits are dB above -9 dBm.
- **PSK and 16QAM transmission.** Writing frequency and power together, 125 k times per second, gives polar modulation: 16QAM at 31.25 kBd without symbol errors in 1968, 64QAM with 5 in 2468.
- **Fast power reading**, about 110 k reads per second: `0x08be` in FSK, `0x08bd` in LoRa, both -value/2 dBm.
- **More receive gain than "boosted".** `0x08ac` = `0x97` received 68 % of LoRa packets near the limit, the documented boosted value `0x96` 40 % (410 packets each, antenna noise removed). That is worth 0.4 +/- 0.2 dB, and only in a quiet place.
- **Manual receive gain.** `0x089f`: 0 to 3 minimum, 4 to 6 maximum, 7 automatic.
- **LoRa receiver state.** `0x0773` shows search, preamble, sync word and payload live; `0x074d:0x074e` counts preambles without the right sync word.
- **FSK continuous receive that keeps receiving.** On this chip it goes deaf after one to three packets; writing 0, then 7 to `0x089f` after each packet cures it.
- **Fast spectrum scan.** Retuning by registers during receive: 26 MHz in 131 steps in 7.7 ms. With the band divider `0x08dd` it also jumps between bands.
- **Frequency hopping inside a LoRa packet**, which the chip does not offer: received over 8 channels with a jump at every symbol (1 ms), 125 of 126 packets with the timing tuned. The transmitter hops the same way.
- **Own code in the radio.** Commands `0x9A` to `0x9C` run code from the patch RAM at 16 million instructions per second, and a routine address in RAM lets it run at each event of a normal receiver. Examples: a LoRa repeater without any SPI command that drops packets with a CRC error (`exp120`) and a cure for FSK continuous receive (`exp116`).
- **ROM window.** Bit 4 of `0x0610` shows the ROM (16 of the 22 bits of each CoolRISC 816 instruction) and the patch RAM. Own code runs from there.

All registers in one table: [docs/REGISTERS.md](docs/REGISTERS.md). Results, limits and failed attempts: [docs/STATE.md](docs/STATE.md). Each `host/expNN_*.py` is one experiment.

## Earlier work
[antirez/sx1262-adsb](https://github.com/antirez/sx1262-adsb) already used the fast power reading `0x08be`, own code inside the chip and tuning to 1090 MHz.
[RadioLib](https://github.com/jgromes/RadioLib) names several of the registers. Details: [docs/REGISTERS.md](docs/REGISTERS.md).

## Warnings
- Do not use `0x04` instead of `0x44`: it puts test data on DIO2, which drives the antenna switch on this module.
- `0x0883` acts at once and can raise the output to the maximum of the chip. Follow your local radio rules.
- The ROM is Semtech's code. This repository does not contain it; the scripts read it from your own chip.

## Use
`python host/iq.py rx FILE.cf32 --freq 916e6 --rate 500e3 --seconds 2` records I/Q; `tx` sends a file, limited in band, power and time.

Build `firmware/` with PlatformIO (it replaces the firmware on the board), then run the experiments from `host/` with Python, NumPy and pyserial.
`host/hackrf.py` expects libhackrf from radioconda.
