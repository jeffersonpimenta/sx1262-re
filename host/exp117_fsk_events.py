"""What distinguishes the three events of an FSK packet for a routine at the event pointer? Record of some registers before the FSK routine of the ROM runs, for the first events after entering
receive (only the first packet is received without the cure)."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp50_fsk_rearm import setup
import patch
from asm816 import *
from exp111_repeater import ALL
from exp116_fsk_cure import F, ROM, M, install
REG = [0x058B, 0x0803, 0x05A1, 0x06B0, 0x06B1, 0x06B2, 0x06B3, 0x001B]
def hook(): return [[push(x) for x in ALL], ptr(0, 0x0380), ptr(1, M), ld("i0l", 1, 4), [[ptr(1, a), ld("r3", 1), st("r3", 0), reg("inc", "i0l", "i0l")] for a in REG], imm("or_", "i0l", 0x80), ptr(1, M), st("i0l", 1, 4), j("call", ROM), [pop(x) for x in ALL[::-1]], RET]
n = len(commands(None, install(0))); W = commands(None, install(0x8000 + n)) + assemble(hook(), 0x8000 + n)
if __name__ == "__main__":
    y = np.load("../captures/fsk_packet.npy"); w = np.r_[y, np.zeros(120000)]
    with SX() as r, HackRF() as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False); h.tx(F, 20, w); print("registers", " ".join("%04x" % a for a in REG))
        for k in range(5):
            setup(r); r.wr(M, 0, 0, 0, 0, 0x80); r.wr(0x380, *([0] * 128)); r.rx(); r.x(0x9A, 0); time.sleep(.2); m = r.rd(M + 4)[0]; e = r.rd(0x380, 128)
            print("run %d: " % k, " | ".join(e[i:i + 8].hex(" ") for i in range(0, (m - 0x80) & 127, 8)))
        r.x(2, 3, 255); print("0x058b after ClearIrqStatus", r.rd(0x58B).hex()); h.stop(); r.init()
