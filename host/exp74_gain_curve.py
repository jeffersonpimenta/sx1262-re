"""How many dB are the gain levels worth? Share of packets received against level for 0x94, 0x96, 0x97, levels and values in random order, antenna isolated.
The 50 % points come from a logistic fit with one common slope; the errors from resampling the single looks."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
V = [0x94, 0x96, 0x97]; LV = np.arange(-7, .1, 1); rng = np.random.default_rng(12); y = np.load(FILE); per = (len(y) + 8000) / 4e6; look = []
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); listen(r); t0 = time.time()
    while time.time() - t0 < 50:
        for d in rng.permutation(LV):
            h.stop(); h.tx(F0, 0, np.r_[y * 10 ** (d / 20), np.zeros(8000)]); r.cmd("e", 0)
            for v in rng.permutation(V): r.standby(); r.wr(0x8AC, int(v)); r.x(0, 0, 0, 0, 0, 0, 0); r.x(0x82, 0xFF, 0xFF, 0xFF); t = time.time(); time.sleep(.42); s = stats(r)[0]; n = int((time.time() - t) / per); look.append((int(v), d, min(s, n), n))
    r.wr(0x8AC, 0x94); r.cmd("e", 1); h.stop()
L = np.array(look, float)
for v in V: print("%02x: " % v + "  ".join("%+.0f dB %d/%d" % (d, *L[(L[:, 0] == v) & (L[:, 1] == d)][:, 2:].sum(0)) for d in LV))
def fit(L):
    best = None
    for k in np.arange(.8, 6, .4):
        tot = 0; c = []
        for v in V:
            q = L[L[:, 0] == v]; g = np.arange(-9, 2, .1); P = np.clip(.97 / (1 + np.exp(-k * (q[:, 1][None] - g[:, None]))), 1e-4, 1 - 1e-4); ll = (q[:, 2] * np.log(P) + (q[:, 3] - q[:, 2]) * np.log(1 - P)).sum(1); tot += ll.max(); c.append(g[ll.argmax()])
        if best is None or tot > best[0]: best = (tot, k, c)
    return best[2]
m = fit(L); B = np.array([fit(L[rng.integers(0, len(L), len(L))]) for _ in range(60)]); print("50 %% points dB: %s | 0x96 better than 0x94 by %.1f +/- %.1f dB, 0x97 better than 0x96 by %.1f +/- %.1f dB (%d looks)" % (np.round(m, 1).tolist(), m[0] - m[1], (B[:, 0] - B[:, 1]).std(), m[1] - m[2], (B[:, 1] - B[:, 2]).std(), len(L)))
