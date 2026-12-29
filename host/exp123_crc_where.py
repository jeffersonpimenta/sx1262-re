"""Where is the CRC result when the event "packet done" (0x0773 = 1) arrives? The flags at 0x058b are raised only after our routine has returned. Our code copies 256 addresses to 0x0400 at this event,
before or after the ROM routine; compared over good packets and three kinds of bad ones."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from asm816 import *
from exp111_repeater import ALL, F, FS, M, RX, install, setup
from exp112_repeater_loop import link
def copy(l): return [ptr(0, M), ld("r3", 0, 7), ld("r2", 0, 8), reg("move", "i1h", "r3"), reg("move", "i1l", "r2"), ptr(0, 0x0400), l + ":", ld("r2", 1), st("r2", 0), reg("inc", "i1l", "i1l"), reg("inc", "i0l", "i0l"), j("nz", l)]
def loop():
    return ["rx:", [push(x) for x in ALL], ptr(1, 0x0773), ld("r3", 1), imm("cmp", "r3", 1), j("nz", "plain"), ptr(0, M), ld("a", 0, 1), reg("inc", "a", "a"), st("a", 0, 1), imm("cmp", "a", 1), j("nz", "plain"),
            ld("r3", 0, 6), imm("cmp", "r3", 0), j("nz", "after"), copy("c1"), "plain:", j("call", RX), j("always", "end"), "after:", j("call", RX), copy("c2"), "end:", [pop(x) for x in ALL[::-1]], RET]
def spoil(y, k, n, d): b, s = y.copy(), 4096; e = len(y) - 4000 - k * s; b[e - n * s:e] = y[e - (n + d) * s:e - d * s]; return b
if __name__ == "__main__":
    y = np.load(FILE); n = len(commands(None, install(0, 0))); W = commands(None, install(0x8000 + n, 0)) + link(loop(), 0x8000 + n); z = np.zeros(8000000)
    kinds = [("good", y)] * 4 + [("bad", spoil(y, *q)) for q in ((2, 6, 8), (4, 8, 9), (3, 6, 7), (2, 8, 10))]
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False)
        for base in (0x0700, 0x0000, 0x0500, 0x0800):
            for after in (0, 1):
                S = []; c = []
                for name, p in kinds:
                    setup(r); r.x(0, 0, 0, 0, 0, 0, 0); r.wr(M, 0, 0, 0, 0, 0, 0, after, base >> 8, 0); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255)
                    h.tx(F, 20, np.r_[p, z]); time.sleep(.2); h.stop(); s = r.x(0x10, read=7); c.append(tuple(int.from_bytes(s[2 + 2 * i:4 + 2 * i], "big") for i in range(2))); S.append(list(r.rd(0x400, 256)) if r.rd(M + 1, 1)[0] else [0] * 256)
                S = np.array(S); c = np.array(c); G, B = S[c[:, 0] == 1], S[c[:, 1] == 1]; hit = []
                for a in range(256):
                    for bit in range(8):
                        g, b = G[:, a] >> bit & 1, B[:, a] >> bit & 1
                        if g.min() == g.max() and b.min() == b.max() and g[0] != b[0]: hit.append("%04x.%d good=%d" % (base + a, bit, g[0]))
                print("%04x %s ROM routine | good %d, bad %d | bits that tell:" % (base, ("before", "after")[after], len(G), len(B)), hit, flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
