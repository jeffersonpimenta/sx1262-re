"""All events of the first packets after arming: 0x0773, flags 0x058b and 0x0803 before the ROM routine, flags after it (RxDone and CRC error are cleared by our code after each event). Complete packets, bad ones, and one cut in the middle."""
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
def loop():
    return ["rx:", [push(x) for x in ALL], ptr(1, 0x0773), ld("r3", 1), push("r3"), ptr(1, 0x058B), ld("r2", 1), push("r2"), j("call", RX), pop("r2"), pop("r3"),
            ptr(0, M), ld("i0l", 0, 9), st("r3", 0, 0), st("r2", 0, 1), ptr(1, 0x058B), ld("r2", 1), st("r2", 0, 2), ptr(1, 0x0773), ld("r3", 1), st("r3", 0, 3),
            ptr(1, 0x058B), imm("move", "r2", 0x42), st("r2", 1), ptr(0, M), ld("a", 0, 9), imm("add", "a", 4), st("a", 0, 9), [pop(x) for x in ALL[::-1]], RET]
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); g = np.zeros(120000); quiet = np.zeros(8000000); n = len(commands(None, install(0, 0))); W = commands(None, install(0x8000 + n, 0)) + link(loop(), 0x8000 + n)
    waves = {"3 good": [y, g, y, g, y, quiet], "bad good bad": [bad, g, y, g, bad, quiet], "good cut good": [y, g, y[:130000], np.zeros(400000), y, quiet]}
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False)
        for name, q in list(waves.items()) * 2:
            setup(r); r.x(0, 0, 0, 0, 0, 0, 0); r.wr(M, *([0] * 9), 0x80); r.wr(0x380, *([0] * 128)); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255)
            h.tx(F, 20, np.concatenate(q)); time.sleep(.5); h.stop(); time.sleep(.02); k = (r.rd(M + 9, 1)[0] - 0x80) // 4; b = r.rd(0x380, 128); s = r.x(0x10, read=7)
            print("%-13s 0773/flags before, flags/0773 after:" % name, " ".join(b[4 * i:4 * i + 4].hex() for i in range(min(k, 32))), "| counters", [int.from_bytes(s[2 + 2 * i:4 + 2 * i], "big") for i in range(3)], flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
