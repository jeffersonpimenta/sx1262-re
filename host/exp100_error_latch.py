"""exp99 used equal packets, so an old value looks like a new one. Here packets at -8 and +8 kHz alternate: at which moment, relative to the state 0x0773, does 0x076b change to the
new packet? 0x076f (level) is watched too: the two kinds differ by 10 dB."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
y = np.load(FILE); t = np.arange(len(y)) / 4e6; g = np.zeros(80000)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); listen(r); h.tx(F0, 26, np.r_[y * np.exp(-2j * np.pi * 8e3 * t), g, .316 * y * np.exp(2j * np.pi * 8e3 * t), g]); time.sleep(.1); E = []; a = time.time()
    while time.time() - a < 15: b = r.rd(0x76B, 9); E.append((time.perf_counter() * 1e3, b[8], (b[0] & 15) << 4 | b[1] >> 4, b[4]))
    h.stop()
E = np.array(E); s = E[:, 1]; neg = E[:, 2] > 127; T5 = E[1:, 0][(s[1:] == 5) & (s[:-1] != 5)]; T3 = E[1:, 0][(s[1:] == 3) & (s[:-1] != 3)]; print("%d reads, %.2f ms each; payload starts %d" % (len(E), np.median(np.diff(E[:, 0])), len(T5)))
for nm, c in (("0x076b sign", np.flatnonzero(np.diff(neg.astype(int))) + 1), ("0x076f", np.flatnonzero(np.abs(np.diff(E[:, 3])) > 4) + 1)):
    d = []
    for i in c: k = T5[np.argmin(np.abs(T5 - E[i, 0]))]; d.append(E[i, 0] - k)
    print("%s changes %d times; ms from the nearest payload start: median %.1f, 5 to 95 %%: %.1f to %.1f; state then: %s" % (nm, len(c), np.median(d) if d else np.nan, *(np.percentile(d, (5, 95)) if d else (0, 0)), dict(zip(*np.unique(s[c].astype(int), return_counts=True)))))
