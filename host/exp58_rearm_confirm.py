"""Candidates of exp57 against control, interleaved in random order, 60 tries each, decided before the run: a real effect must differ from control with p < 0.001."""
import time
from math import comb
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp56_core import irq, fresh, comes, flip
Q = [None, (0x6BE, 6), (0x6B6, 0), (0x6BE, 7), "leave"]; N = 60; T = {q: [0, 0] for q in Q}
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load("../captures/fsk_packet.npy"), np.zeros(40000)]; per = len(w) / 4e6; h.tx(F0, 20, w); rng = np.random.default_rng(1); t0 = time.time()
    for _ in range(N):
        for i in rng.permutation(len(Q)):
            q = Q[i]; fresh(r)
            if q == "leave": r.x(0xC1); r.x(0x82, 0xFF, 0xFF, 0xFF)
            elif q: flip(r, *q)
            T[q][0] += comes(r, 1.6 * per); T[q][1] += 1
        if time.time() - t0 > 45: break
    h.stop()
def p(a, n, b, m): return sum(comb(n, i) * comb(m, a + b - i) for i in range(a, min(n, a + b) + 1) if a + b - i <= m) / comb(n + m, a + b)
c, m = T[None]
for q, (a, n) in T.items(): print("%-22s %d of %d%s" % ("control" if q is None else q if q == "leave" else "%03x bit %d" % q, a, n, "" if q is None else "  p = %.2g" % p(a, n, c, m)))
