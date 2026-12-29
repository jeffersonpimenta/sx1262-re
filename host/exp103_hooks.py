"""When does the ROM go through the patch addresses 0x8000 to 0x8004? Each counts its calls in RAM, keeps all registers and returns what Semtech's patch returns.
Also: does 0xD9 have to come first, and what does it run?"""
import time
from sx import SX
import patch
from asm816 import *
M = 0x0340
def count(k, end):
    s = ["stat", "a", "i0l", "i0h"]
    return [[push(x) for x in s], ptr(0, M + k), ld("a", 0), reg("inc", "a", "a"), st("a", 0), [pop(x) for x in s[::-1]], end]
def show(r, name): print("%-34s v0-v4 %s  d9 9a 9b 9c %s  status %02x errors %04x" % (name, " ".join("%3d" % x for x in r.rd(M, 5)), " ".join("%d" % x for x in r.rd(M + 8, 4)), r.status(), r.errors()))
W = commands(*[count(8 + k, ret()) for k in range(4)], vectors=[count(k, ret(0)) for k in range(4)] + [count(4, RETI)])
with SX() as r:
    r.init(); r.wr(M, *([0] * 16)); patch.load(r, W, run=False); show(r, "loaded")
    r.x(0x9C, 0); time.sleep(.005); show(r, "9C without D9")
    r.x(0xD9); time.sleep(.005); show(r, "D9")
    r.x(0xD9); time.sleep(.005); show(r, "D9 again")
    r.x(0x9C, 0); time.sleep(.005); show(r, "9C")
    r.x(0xD9, 0, 0); time.sleep(.005); show(r, "D9 with parameters")
    r.standby(); show(r, "standby"); r.fsk(); show(r, "FSK set"); r.freq(916e6); show(r, "frequency"); r.rx(); show(r, "FSK receive"); time.sleep(.2); show(r, "200 ms later")
    r.x(0x15, read=2); show(r, "GetRssiInst"); r.x(0x12, read=3); show(r, "GetIrqStatus"); r.standby(); show(r, "standby")
    r.lora(); show(r, "LoRa set"); r.rx(); show(r, "LoRa receive"); time.sleep(.2); show(r, "200 ms later")
    r.standby(); r.x(0x08, 2, 0, 2, 0, 0, 0, 0, 0); r.x(0x82, 0, 6, 0x40); time.sleep(.1); show(r, "receive with timeout 25 ms"); print("irq", r.x(0x12, read=3).hex()); r.x(2, 3, 255)
    r.x(0xC5); time.sleep(.02); show(r, "CAD"); r.x(0xC1); show(r, "FS"); r.standby(); show(r, "standby")
