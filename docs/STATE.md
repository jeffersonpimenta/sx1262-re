# State

Goal: find and document undocumented functions of the SX1262 (Wio-SX1262 on a XIAO ESP32-S3), with a HackRF as reference.

## Found from Semtech's public spectral scan patch (static analysis only)
- 386 words of 22 bits, consistent with a CoolRISC 816 core; all 55 branches land inside the patch, loaded at 0x8000.
- The core uses the SPI register addresses as its data space (0x0320, 0x07CD, 0x089B). It also reads 0x08BE, not in the datasheet.

## Hardware
- Pins (board-to-board connector): SCK 7, MISO 8, MOSI 9, NSS 41, RESET 42, BUSY 40, DIO1 39, RF switch 38. TCXO on DIO3, 1.8 V.
- OPEN: RESET and BUSY work (BUSY falls 1.5 ms after reset), but SPI is dead: MISO is never driven and SetSleep does not raise BUSY.
  The ESP32 side is good (firmware command `t`). No other GPIO works as NSS. Suspect: contact of the connector.

## Next
1. `host/wait_radio.py`, then `host/exp01_dump.py` (read only).
