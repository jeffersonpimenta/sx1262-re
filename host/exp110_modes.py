"""Address of the event routine (RAM 0x0093:0x0094), command bytes and interrupt flags in each mode, also during a LoRa packet and a carrier (-9 dBm, 924 MHz, 60 ms at most)."""
import time
from sx import SX
F = 924e6
def show(r, n): print("%-26s status %02x pointer %s  0x1a-0x23 %s  0x9a-0xa1 %s  0x58a %s" % (n, r.status(), r.rd(0x93, 2).hex(), r.rd(0x1A, 10).hex(" "), r.rd(0x9A, 8).hex(), r.rd(0x58A, 2).hex()))
with SX() as r:
    r.init(F); r.cmd("f", 8000000); show(r, "standby"); r.x(0x80, 1); show(r, "standby XOSC"); r.x(0xC1); time.sleep(.01); show(r, "FS")
    r.fsk(); r.freq(F); r.rx(); show(r, "FSK receive"); r.standby(); show(r, "standby"); r.lora(); r.rx(); show(r, "LoRa receive")
    r.standby(); r.x(0x82, 0, 0x10, 0); time.sleep(.01); show(r, "LoRa receive with timeout"); time.sleep(.1); show(r, "after the timeout"); r.standby(); r.x(0xC5); show(r, "CAD"); time.sleep(.02)
    r.tx_setup(F); r.lora(7, 4); r.x(0x8C, 0, 8, 0, 16, 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *range(16)); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); r.x(2, 3, 255)
    r.x(0x83, 0, 0x19, 0); time.sleep(.02); show(r, "LoRa packet on air"); time.sleep(.1); show(r, "after the packet"); r.standby()
    r.tx_setup(F); r.fsk(); r.x(0x8C, 0, 32, 0x05, 32, 0, 0, 100, 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x83, 0, 0x19, 0); time.sleep(.006); show(r, "FSK packet on air"); time.sleep(.1); r.standby(); show(r, "standby")
