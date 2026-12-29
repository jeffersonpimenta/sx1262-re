"""Own code in the background of a normal receiver. The main loop of the ROM (0x1c99) calls, after every event, the routine whose address is in RAM 0x0093:0x0094 (0x1492 in LoRa
receive). Command 0x9A replaces it by our routine, which writes a record and then jumps to the original one. Asked: is BUSY free, are as many packets received as without the hook
(in turn, 2 s each), at which events does it run? The HackRF replays the packet of exp47; the radio does not transmit."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
import patch
from asm816 import *
M, B, ROM = 0x0340, 0x0380, 0x1492
LOG = [0x0773, 0x0774, 0x0795, 0x08BD]                    # state, length from the header, live SNR, power
S = ["stat", "a", "i0l", "i0h", "i1l", "i1h"]
def hook():
    """RAM M: 16 bit count of calls; M+4: write place in the ring of 128 bytes"""
    return ["hook:", [push(x) for x in S], ptr(0, M), ld("a", 0, 0), reg("inc", "a", "a"), st("a", 0, 0), ld("a", 0, 1), reg("incc", "a", "a"), st("a", 0, 1), ptr(0, B), ptr(1, M), ld("i0l", 1, 4),
            [[ptr(1, a), ld("a", 1), st("a", 0), reg("inc", "i0l", "i0l")] for a in LOG], imm("or_", "i0l", 0x80), ptr(1, M), st("i0l", 1, 4),
            [pop(x) for x in S[::-1]], j("always", ROM)]
def install(a):
    """only if the pointer is the expected one; result (1 or 0xee) at M+5"""
    return [ptr(0, 0x0093), ptr(1, M), ld("a", 0, 0), imm("cmp", "a", ROM >> 8), j("nz", "no"), ld("a", 0, 1), imm("cmp", "a", ROM & 255), j("nz", "no"),
            imm("move", "a", a >> 8), st("a", 0, 0), imm("move", "a", a & 255), st("a", 0, 1), imm("move", "a", 1), st("a", 1, 5), ret(), "no:", imm("move", "a", 0xEE), st("a", 1, 5), ret(FAIL)]
n = len(commands(None, install(0))); W = commands(None, install(0x8000 + n)) + assemble(hook(), 0x8000 + n); assert len(W) < 2048
if __name__ == "__main__":
    y = np.load(FILE); w = np.r_[y, np.zeros(120000)]; per = len(w) / 4e6; N = [[], []]
    with SX() as r, HackRF() as h:
        r.cmd("N", 0); r.init(F0); r.cmd("f", 8000000); patch.load(r, W, run=False); print(len(W), "words of patch RAM"); h.tx(F0, 20, w)
        for k in range(8):
            p = k & 1; listen(r); a = time.perf_counter()
            if p:
                r.wr(M, 0, 0, 0, 0, 0x80, 0); r.wr(B, *([0] * 128)); r.x(0x9A, 0); time.sleep(.002); ok = r.rd(M + 5)[0]; busy = r.cmd("p")
            time.sleep(2 - (time.perf_counter() - a)); s = stats(r); N[p].append(s[0])
            if p: q = r.rd(M, 6); c = q[1] << 8 | q[0]; last = (ok, busy, r.rd(0x93, 2).hex(), c, s); ring = r.rd(B, 128); at = q[4] - 128; b = r.x(0x13, read=3); pay = r.x(0x1E, b[3], read=17)[-16:]; ps = r.x(0x14, read=4)[2:]
        h.stop(); e = np.frombuffer(ring[at:] + ring[:at], np.uint8).reshape(-1, 4).astype(int)
        print("packets in 2 s without hook", N[0], "with hook", N[1], "(replay every %.1f ms)" % (per * 1e3))
        print("installed %d, %s, pointer %s, calls %d, [packets, CRC, header errors] %s: %.2f calls for each packet" % (*last, last[3] / max(1, last[4][0])))
        print("last payload", pay, "SnrPkt %.2f dB" % (np.int8(ps[1]) / 4))
        print("records (state, length, SNR dB, power dBm):", " ".join("%d/%d/%.1f/%.0f" % (a, b, np.int8(np.uint8(c)) / 4, -d / 2) for a, b, c, d in e))
        r.init(); print("after reset:", r.rd(0x320, 15), "pointer", r.rd(0x93, 2).hex(), "status %02x errors %04x" % (r.status(), r.errors()))
