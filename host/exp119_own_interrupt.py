"""Can code in the radio raise an interrupt for the host? Command 0x9A writes one bit to 0x0589; the matching DIO1 mask is set or not. DIO1 is read by the ESP32. Bits 0 (TxDone) and 7 (CadDone) in standby."""
import time
from sx import SX
import patch
from asm816 import *
with SX() as r:
    r.cmd("N", 0); r.init()
    patch.load(r, commands(None, [ptr(1, 0x9A), ld("r3", 1), ptr(0, 0x0589), st("r3", 0), ret()]), run=False)
    for bit in (1, 0x80):
        for mask in (bit, 0):
            r.x(8, 3, 0xFF, 0, mask, 0, 0, 0, 0); r.x(2, 3, 255); a = r.cmd("p"); r.x(0x9A, bit); time.sleep(.002); b = r.cmd("p"); i = r.x(0x12, read=3)[2:].hex(); r.x(2, 3, 255); print("bit %02x, DIO1 mask %02x: before %s, after %s, GetIrqStatus %s, cleared %s" % (bit, mask, a[-6:], b[-6:], i, r.cmd("p")[-6:]))
    r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
