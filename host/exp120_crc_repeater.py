"""The repeater of exp112 that looks at the CRC result. The ROM routine for "packet done" puts the new interrupt flags in RAM 0x0099 (low byte) and 0x0098; the main loop copies them to 0x0589/0x0588 only after our
code has returned (exp121 to 123), so 0x058b still shows the packet before. Our code reads bit 6 (CRC error) of 0x0099 and does not answer when it is set. Mode 2 also takes RxDone and CRC error out of 0x0099: the host gets no interrupt.
Bad packets: the same recording with 6 symbols of the payload replaced by other symbols of it; the header stays good. Controls: mode 0 = no check; good packets only.
After a packet without an answer the next one lies further on in the buffer. RAM 0x02a9 holds its start, and our code gives it to the ROM routine of SetBufferBaseAddress; otherwise the old data go out (exp125, exp126).
A ring at 0x0350 holds 0x0099 for each packet, + 0x80 when it was answered. At most 5 transmissions for each arming, 924 MHz, -9 dBm."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from asm816 import *
from exp111_repeater import ALL, DISPATCH, F, FS, M, RX, install, rom_command, setup, wait
from exp112_repeater_loop import TX, link, point
def loop(base=1, ms=0):
    inc = lambda k: [ptr(0, M), ld("a", 0, k), reg("inc", "a", "a"), st("a", 0, k)]
    save, back = [push(x) for x in ALL], [[pop(x) for x in ALL[::-1]], RET]
    return ["rx:", save, ptr(1, 0x0773), ld("r3", 1), push("r3"), j("call", RX), pop("r3"), imm("cmp", "r3", 1), j("nz", "end"), inc(1),
            ptr(1, 0x0099), ld("r2", 1), ld("i0l", 0, 1), imm("add", "i0l", 0x4F), imm("move", "i0h", 3), st("r2", 0), ptr(0, M), imm("and_", "r2", 0x40), imm("cmp", "r2", 0), j("z", "good"),
            inc(6), ld("r3", 0, 7), imm("cmp", "r3", 0), j("z", "good"), imm("cmp", "r3", 2), j("nz", "end"), ld("r2", 1), imm("and_", "r2", 0xBD), st("r2", 1), j("always", "end"),
            "good:", ptr(0, M), ld("r3", 0, 2), imm("cmp", "r3", 0), j("z", "end"), reg("dec", "r3", "r3"), st("r3", 0, 2), ld("i0l", 0, 1), imm("add", "i0l", 0x4F), ld("r2", 0), imm("or_", "r2", 0x80), st("r2", 0),
            ptr(0, 0x02A9), ld("r3", 0) if base else imm("move", "r3", 0), ptr(0, 0x0400), reg("move", "i0l", "r3"), imm("move", "a", ord("S")), st("a", 0, 0),
            ptr(0, 0x009A), st("r3", 0, 0), imm("move", "a", 0), st("a", 0, 1), imm("move", "r3", 0x0F), j("call", DISPATCH), wait(ms), rom_command(3, 0, 0x19, 0), point("tx"), "end:", back,
            "tx:", save, inc(4), j("call", TX), ptr(0, 0x0093), ld("a", 0, 0), j("nz", "end2"), rom_command(2, 255, 255, 255), point("rx"), inc(5), "end2:", back]
def build(base=1, ms=0): n = len(commands(None, install(0, 0))); return commands(None, install(0x8000 + n, 0)) + link(loop(base, ms), 0x8000 + n)
def spoil(y):
    b, s = y.copy(), 4096; e = len(y) - 4000 - 2 * s     # whole symbols near the end of the payload
    b[e - 6 * s:e] = y[e - 14 * s:e - 8 * s]; return b
def watch(r, sec, limit=.15):
    """wait, but stop the radio when it transmits without a break for longer than the limit"""
    t0 = time.time(); on = None
    while time.time() - t0 < sec:
        if r.status() >> 4 & 7 == 6:
            on = on or time.time()
            if time.time() - on > limit: r.standby(); print("STOPPED: transmitting for more than %.0f ms" % (limit * 1e3)); return
        else: on = None
if __name__ == "__main__":
    y = np.load(FILE); bad = spoil(y); gap = np.zeros(340000)      # 85 ms: room for the answer of 52 ms
    W = build(); sets = dict(good=[y], bad=[bad], mixed=[y, bad, bad])
    with SX() as r, HackRF(fs=FS) as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); patch.load(r, W, run=False); print(len(W), "words")
        for name, check in [("good", 1), ("bad", 1), ("bad", 2), ("bad", 0), ("mixed", 1), ("mixed", 2)] * 3:
            w = np.concatenate([np.r_[p, gap] for p in sets[name]]); setup(r); r.x(0, 0, 0, 0, 0, 0, 0); r.wr(M, *([0] * 8)); r.wr(M + 2, 5); r.wr(M + 7, check); r.wr(0x350, *([0] * 32))
            r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255); h.tx(F, 20, w); watch(r, 1.4); h.stop(); time.sleep(.08); m = r.rd(M, 8); s = r.x(0x10, read=7)
            print("%-5s mode %d | seen %2d, CRC bad %2d, answered %d, back to receive %d | radio's own counters: packets, CRC, header %s | irq %s status %02x" % (name, check, m[1], m[6], 5 - m[2], m[5], [int.from_bytes(s[2 + 2 * i:4 + 2 * i], "big") for i in range(3)], r.x(0x12, read=3)[2:].hex(), r.status()), "| ring", r.rd(0x350, min(m[1], 32)).hex(" "), flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
