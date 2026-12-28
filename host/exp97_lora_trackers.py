"""Which registers of the LoRa modem (0x0700 to 0x07ff, read only) follow the frequency offset or the level of a received packet? The recorded packet is played back at
offsets of -20 to +20 kHz and at three levels, in random order; the block is read right after each good packet. Rank correlation of every byte, and of every pair of
neighbours as a signed 16 bit number. Control: the same test against a shuffled list of offsets; the largest value there is the bar to beat."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
y = np.load(FILE); t = np.arange(len(y)) / 4e6; rng = np.random.default_rng(23); D = []; X = []
def rank(a): return np.argsort(np.argsort(a + 1e-6 * rng.normal(size=len(a)))).astype(float)
def corr(V, x): R = np.array([rank(v) for v in V.T]); return np.nan_to_num(np.corrcoef(np.vstack([R, rank(x)]))[-1, :-1])
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); listen(r); a = time.time()
    while time.time() - a < 36:
        off, g = rng.integers(-20, 21) * 1e3, int(rng.choice((10, 18, 26))); h.tx(F0, g, np.r_[y * np.exp(2j * np.pi * off * t), np.zeros(80000)]); r.x(2, 3, 0xFF); e = time.time() + .35; n = 0
        while time.time() < e and n < 3:
            if r.x(0x12, read=3)[3] & 2:
                n += 1; b = r.rd(0x700, 256)
                if n > 1: D.append(list(b)); X.append((off, g))
                r.x(2, 3, 0xFF)
        h.stop()
D = np.array(D, float); X = np.array(X, float); print("%d packets" % len(D)); W = D[:, :-1] * 256 + D[:, 1:]; W -= 65536 * (W > 32767); S = D - 256 * (D > 127)
for name, x in (("offset", X[:, 0]), ("level", X[:, 1])):
    for kind, V in (("byte", S), ("pair", W)):
        k = np.flatnonzero(V.std(0) > 0); c = corr(V[:, k], x); bar = max(np.abs(corr(V[:, k], rng.permutation(x))).max() for _ in range(5)); o = np.argsort(-np.abs(c))[:10]
        print("%s, %s (bar %.2f): %s" % (name, kind, bar, "  ".join("%03x %+.2f" % (0x700 + k[i], c[i]) for i in o if abs(c[i]) > bar)), flush=True)
np.savez("../captures/exp97.npz", D=D, X=X)
