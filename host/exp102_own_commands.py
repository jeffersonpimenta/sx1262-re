"""Commands of our own: the ROM command table sends opcodes 0xD9, 0x9A, 0x9B, 0x9C to fixed addresses in the patch RAM. A patch written from nothing (asm816.py, no word copied)
leaves a different mark for each and copies its parameters. Then: which other opcodes arrive there, and which RAM is free."""
import time
from sx import SX
import patch
from asm816 import *
M = 0x0340      # marks
def body(k): return [ptr(0, M), imm("move", "a", 0xC0 + k), st("a", 0, k), ld("r3", 0, 8 + k), reg("inc", "r3", "r3"), st("r3", 0, 8 + k),
                     ptr(1, 0x009A), [[ld("a", 1, n), st("a", 0, 16 + n)] for n in range(8)], ret()]
with SX() as r:
    r.init()
    # free RAM: which bytes keep a written value and are not touched for 50 ms and by a change of mode
    old = r.rd(0, 0x600); ok = []
    for a in list(range(0x330, 0x580, 16)):
        r.wr(a, *([0x5A] * 16)); time.sleep(.002); q = r.rd(a, 16); r.wr(a, *old[a:a + 16]); ok.append("%03x:%d" % (a, sum(x == 0x5A for x in q)))
    print("bytes that keep a value", " ".join(ok))
    r.init(); r.wr(M, *([0] * 32)); w = commands(*[body(k) for k in range(4)]); print(len(w), "words"); patch.load(r, w, run=False); print("before", r.rd(M, 24).hex())
    for op in (0xD9, 0x9A, 0x9B, 0x9C):
        s = r.x(op, 1, 2, 3, 4, 5, op); time.sleep(.005); print("%02x" % op, r.rd(M, 24).hex(), "status %02x errors %04x" % (r.status(), r.errors()))
    print("bits 5 to 7 of the opcode")
    for hi in range(0, 0x100, 0x20):
        r.wr(M, *([0] * 32)); r.x(hi | 0x1C, 0xAA, 0xBB); time.sleep(.005); print("%02x" % (hi | 0x1C), r.rd(M, 20).hex(), "status %02x" % r.status())
    r.fsk(); r.freq(916e6); r.rx(); print("receive: status %02x %.1f dBm" % (r.status(), r.rssi())); r.wr(M, *([0] * 32))
    r.x(0x9C, 7, 8, 9); time.sleep(.005); print("command during receive", r.rd(M, 20).hex(), "status %02x" % r.status())
