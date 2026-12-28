"""Entering receive at 600 MHz or below makes a jump to 917 MHz fail (exp81): which register holds the band? Registers read in receive at many entry frequencies, twice;
those with one value below and another above a single threshold. Reading only; then the thresholds are narrowed down."""
import time
import numpy as np
from sx import SX
A = list(range(0x580, 0xA00)); F = [160, 200, 250, 300, 340, 380, 420, 460, 500, 550, 600, 650, 700, 780, 860, 915, 1000, 1200, 1400]
def snap(r, f): r.standby(); r.freq(f * 1e6); r.rx(); return np.frombuffer(r.rd(0x580, 0x480), np.uint8).astype(int)
with SX() as r:
    r.init(915e6); r.cmd("f", 11428571); r.fsk(bw=0x09); S = {f: np.array([snap(r, f) for _ in range(3)]) for f in F}; C = []
    for a in range(0x480):
        if any(np.ptp(S[f][:, a]) for f in F): continue
        v = [S[f][0, a] for f in F]; ch = [i for i in range(1, len(F)) if v[i] != v[i - 1]]
        if 0 < len(ch) <= 4: C.append(a); print("%03x: %s" % (0x580 + a, "  ".join(["%02x up to %d" % (v[i - 1], F[i - 1]) for i in ch] + ["%02x up to %d MHz" % (v[-1], F[-1])])))
    def edge(a, lo, hi):
        vl = snap(r, lo)[a]
        while hi - lo > .5: m = (lo + hi) / 2; lo, hi = (m, hi) if snap(r, m)[a] == vl else (lo, m)
        return hi
    for a in C[:8]:
        v = [S[f][0, a] for f in F]; print("%03x changes at" % (0x580 + a), ", ".join("%.1f MHz (%02x to %02x)" % (edge(a, F[i - 1], F[i]), v[i - 1], v[i]) for i in range(1, len(F)) if v[i] != v[i - 1]), flush=True)
