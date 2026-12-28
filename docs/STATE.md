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
- 0x4000 to 0x9FFF is not readable ROM: a constant repeated pattern (bc ee; from 0x8000 four bytes that changed after init).
- Register read rate at 16 MHz SPI: 93 k/s for 4 bytes, 110 k/s for 1 byte.
- Moving in FSK receive: 0x0819 to 0x081c (random numbers, white, no trace of a tone), 0x08be, 0x08c9, 0x08ca, 0x08f3.
  More in LoRa receive: 0x074a, 0x076e, 0x0771, 0x0795, 0x0796, 0x08bd.
- 0x08be is a fast power reading in FSK, -value/2 dBm. In LoRa receive it was constant in the captures of `exp02`.
- Raw I/Q: not found in a register so far (`exp02`: 0x0819, 0x08be, 0x08ca, 0x08f0, 4 bytes each).
- The ripple of 0x08be follows the carrier offset, folded by the read rate (`exp03`, see its output). Origin of the beat unknown.

## Next
1. Tone test over the other registers of 0x0000 to 0x0fff.
2. Own patch in patch RAM: read data memory from inside, try to read the ROM, sample faster than SPI allows.
