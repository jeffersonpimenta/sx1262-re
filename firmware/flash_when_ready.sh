#!/bin/bash
# Waits for the board in bootloader mode (BOOT + RESET), then writes the probe firmware.
# PROBE_SERIAL: USB serial number of the board without colons; no other board is touched.
: "${PROBE_SERIAL:?set PROBE_SERIAL}"
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8; PY=~/.platformio/penv/Scripts/python.exe
for i in $(seq 1800); do
  P=$($PY -c "
from serial.tools import list_ports
print(next((p.device for p in list_ports.comports() if p.vid==0x303a and (p.serial_number or '').replace(':','').upper()=='$PROBE_SERIAL'),''))" | tr -d '\r')
  if [ -n "$P" ]; then
    sleep 1; $PY -m esptool --chip esp32s3 --port "$P" --after watchdog-reset write-flash 0x0 .pio/build/probe/firmware.factory.bin 2>&1 | grep -v "^Writing\|%" | tail -14
    exit "${PIPESTATUS[0]}"
  fi; sleep 2
done; echo "no bootloader"; exit 1
