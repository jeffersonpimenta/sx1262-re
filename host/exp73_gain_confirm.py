"""0x08ac = 97 against the documented boosted 96: packets near the limit, antenna isolated as in exp72, order random in each pair. Fixed before the run: level -5 dB
of HackRF gain 0, as many pairs as fit in 50 s, one sided Fisher test, claim only if p < 0.01."""
import time
from math import comb
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
rng = np.random.default_rng(11); y = np.load(FILE); w = np.r_[y * 10 ** (-5 / 20), np.zeros(8000)]; per = len(w) / 4e6; T = {0x96: [0, 0], 0x97: [0, 0]}; won = [0, 0, 0]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); h.tx(F0, 0, w); listen(r); r.cmd("e", 0); t0 = time.time()
    while time.time() - t0 < 49:
        q = {}
        for v in rng.permutation([0x96, 0x97]):
            v = int(v); r.standby(); r.wr(0x8AC, v); r.x(0, 0, 0, 0, 0, 0, 0); r.x(0x82, 0xFF, 0xFF, 0xFF); t = time.time(); time.sleep(.6); s = stats(r); n = int((time.time() - t) / per); q[v] = min(s[0], n); T[v][0] += q[v]; T[v][1] += n
        won[0 if q[0x97] > q[0x96] else 1 if q[0x97] < q[0x96] else 2] += 1
    r.wr(0x8AC, 0x94); r.cmd("e", 1); h.stop()
(b, m), (a, n) = T[0x96], T[0x97]; p = sum(comb(n, i) * comb(m, a + b - i) for i in range(a, min(n, a + b) + 1) if a + b - i <= m) / comb(n + m, a + b)
print("96: %d of %d (%.0f %%) | 97: %d of %d (%.0f %%) | pairs: 97 better %d, 96 better %d, equal %d | p = %.2g" % (b, m, 100 * b / m, a, n, 100 * a / n, *won, p))
