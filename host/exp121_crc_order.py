"""Which packet escapes the CRC check of exp120? For every packet done, without any answer: flags at 0x058b before and after the ROM routine, and again about 50 us and 1 ms later, in a ring at 0x0380 (16 packets)."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from asm816 import *
from exp111_repeater import ALL, F, FS, M, RX, install, setup
from exp112_repeater_loop import link
from exp120_crc_repeater import spoil
def pause(n, l): return [imm("move", "r0", 0), imm("move", "r1", n), l + ":", reg("dec", "r0", "r0"), j("nz", l), reg("dec", "r1", "r1"), j("nz", l)]   # about 32 us for each n
def loop():
    note = lambda k: [ptr(1, 0x058B), ld("r2", 1), ptr(0, M), ld("i0l", 0, 9), st("r2", 0, k)]
    return ["rx:", [push(x) for x in ALL], ptr(1, 0x0773), ld("r3", 1), push("r3"), ptr(1, 0x058B), ld("r2", 1), push("r2"), j("call", RX), pop("r2"), pop("r3"), imm("cmp", "r3", 1), j("nz", "end"),
            ptr(0, M), ld("i0l", 0, 9), st("r2", 0, 0), note(1), pause(2, "p"), note(2), pause(32, "q"), note(3), ptr(1, 0x058B), imm("move", "r2", 0x40), st("r2", 1),
            ptr(0, M), ld("a", 0, 9), imm("add", "a", 4), st("a", 0, 9), "end:", [pop(x) for x in ALL[::-1]], RET]
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); gap = np.zeros(120000); n = len(commands(None, install(0, 0))); W = commands(None, install(0x8000 + n, 0)) + link(loop(), 0x8000 + n)
    sets = dict(good=[y], bad=[bad], mixed=[y, bad, bad])
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False)
        for name in ("good", "bad", "mixed", "bad"):
            w = np.concatenate([np.r_[p, gap] for p in sets[name]]); setup(r); r.x(0, 0, 0, 0, 0, 0, 0); r.wr(M, *([0] * 9), 0x80); r.wr(0x380, *([0] * 64)); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255)
            h.tx(F, 20, w); time.sleep(1); h.stop(); time.sleep(.08); p = r.rd(M + 9, 1)[0]; g = r.rd(0x380, 64); s = r.x(0x10, read=7); k = min(16, (p - 0x80) // 4)
            print("%-5s before/after/+50us/+1ms:" % name, " ".join(g[4 * i:4 * i + 4].hex() for i in range(k)), "| counters", [int.from_bytes(s[2 + 2 * i:4 + 2 * i], "big") for i in range(3)], flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
