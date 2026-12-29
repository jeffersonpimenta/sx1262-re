"""Does the repeater send the right packet when bad ones came before it without a new SetRx? Where each packet lies in the buffer (0x0400), the pointer of GetRxBufferStatus, and the RAM bytes that follow this pointer."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from exp111_repeater import F, FS, M, setup
from exp120_crc_repeater import build, spoil, watch
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); gap = np.zeros(340000); W = build(); z = np.zeros(8000000); C = {}
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False)
        for q, left in (("g", 0), ("bg", 0), ("bbg", 0), ("bbbg", 0), ("bg", 1), ("bbg", 1), ("gg", 1), ("ggg", 2)):
            w = np.concatenate([np.r_[y if c == "g" else bad, gap] for c in q] + [z]); setup(r); r.wr(M, *([0] * 8)); r.wr(M + 2, left); r.wr(M + 7, 1); r.x(0x9A, 0); time.sleep(.002)
            h.tx(F, 20, w); watch(r, .14 * len(q) + .15); h.stop(); b = r.rd(0x400, 80); p = r.x(0x13, read=3); m = r.rd(M, 8)
            print("%-5s answers allowed %d, sent %d, seen %d | status: length, pointer %s | buffer" % (q, left, left - m[2], m[1], p[2:].hex(" ")), [bytes(b[i:i + 16]) for i in range(0, 80, 16)], flush=True)
            if not left: C[p[3]] = r.rd(0, 0x300) + r.rd(0x700, 0x100) + r.rd(0x800, 0x100)
        k = sorted(C); print("pointers", k, "| addresses that hold the pointer in all cases:", ["%04x" % (i if i < 0x300 else i + 0x400) for i in range(0x500) if len(k) > 2 and all(C[q][i] == q for q in k)])
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
