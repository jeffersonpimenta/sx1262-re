"""FSK continuous receive goes deaf after a packet unless 0x089f is written 0, then 7 (exp59, done over SPI there). Here code in the radio does it: our routine at the event pointer calls the FSK
receive routine of the ROM (0x1422), waits 30 us between the two writes and returns. Three cases in turn: nothing, our routine without the two writes, our routine with them.
The HackRF replays the packet of exp50; the radio does not transmit."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp50_fsk_rearm import setup, stats
import patch
from asm816 import *
from exp111_repeater import ALL
from exp107_event_hook import M
F = 924e6; ROM = 0x1422
def hook(name, cure):
    """RAM M: calls, M+1: cures. A cure at each event destroys the packets, so it must be the last of the three events of a packet: the one
    at which the flags for preamble and sync word (bits 2 and 3 of 0x058b, exp117) are both set already; the routine then clears these two (written as ones, exp118). (The byte counter 0x0803 does not serve: it stays at 64.)"""
    inc = lambda k: [ptr(0, M), ld("a", 0, k), reg("inc", "a", "a"), st("a", 0, k)]
    return [name + ":", [push(x) for x in ALL], ptr(1, 0x058B), ld("r3", 1), imm("and_", "r3", 0x0C), push("r3"), j("call", ROM), inc(0), pop("r3"),
            [imm("cmp", "r3", 0x0C), j("nz", name + "end"), inc(1), ptr(1, 0x058B), imm("move", "r3", 0x0C), st("r3", 1), ptr(0, 0x089F), imm("move", "r3", 0), st("r3", 0), [NOP] * 480, imm("move", "r3", 7), st("r3", 0)] if cure else [], name + "end:", [pop(x) for x in ALL[::-1]], RET]
def install(a): return [ptr(0, 0x0093), ptr(1, M), ld("r3", 0, 0), st("r3", 1, 2), ld("r3", 0, 1), st("r3", 1, 3), imm("move", "r3", a >> 8), st("r3", 0, 0), imm("move", "r3", a & 255), st("r3", 0, 1), ret()]
n = len(commands(None, install(0), install(0))); a = 0x8000 + n; b = a + len(assemble(hook("A", 0), a)); W = commands(None, install(a), install(b)) + assemble(hook("A", 0), a) + assemble(hook("B", 1), b)
if __name__ == "__main__":
    y = np.load("../captures/fsk_packet.npy"); w = np.r_[y, np.zeros(120000)]; per = len(w) / 4e6
    with SX() as r, HackRF() as h:
        r.cmd("N", 0); r.init(F); r.cmd("f", 8000000); print("0x089f is %02x, %d words" % (r.rd(0x89F)[0], len(W))); patch.load(r, W, run=False); h.tx(F, 20, w); N = [[], [], []]; C = [[], [], []]
        for k in range(15):
            p = k % 3; setup(r); r.wr(M, 0, 0, 0, 0); r.rx(); t = time.time()
            if p: r.x(0x99 + p, 0)
            time.sleep(1.5 - (time.time() - t)); s = stats(r); N[p].append(s[0]); C[p].append((s[1], r.rd(M, 4).hex()))
        h.stop()
        for q, c, m in zip(N, C, ("nothing", "our routine, no cure", "our routine with the cure")): print("%-26s packets in 1.5 s (about %.0f sent): %s | CRC errors, RAM %s" % (m, 1.5 / per, q, c))
        r.init(); print("0x089f %02x status %02x errors %04x" % (r.rd(0x89F)[0], r.status(), r.errors()))
