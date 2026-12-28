"""exp84 with the moment of the jump varied: success against the time of the register write. If only the timing limits it, there is a value where nearly all packets
are right. Each try is recorded with its own measured time, so the jitter of USB is part of the result, not an error."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0
from exp47_replay import listen, FILE
y = np.load(FILE); n = len(y); J = 4e5; cut = int(35e-3 * 4e6); ph = np.where(np.arange(n) < cut, 0, 2 * np.pi * J * (np.arange(n) - cut) / 4e6); L = []; rng = np.random.default_rng(15)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); h.tx(F0, 20, np.r_[y * np.exp(1j * ph), np.zeros(60000)]); listen(r); t0 = time.time()
    while time.time() - t0 < 46:
        w = rng.uniform(19.5e-3, 24.5e-3); r.wr(0x88B, *frf(F0)); r.x(2, 3, 0xFF); e = time.time() + .3
        while r.rd(0x773)[0] == 5 and time.time() < e: pass
        b = time.perf_counter(); e = time.time() + .3
        while r.rd(0x773)[0] != 5 and time.time() < e: b = time.perf_counter()
        a = time.perf_counter()
        while time.perf_counter() - a < w: pass
        c = time.perf_counter(); r.wr(0x88B, *frf(F0 + J)); d = time.perf_counter(); e = time.time() + .08; f = 0
        while time.time() < e and not f & 2: f = r.x(0x12, read=3)[3]
        if f & 2: L.append(((c + d) / 2 * 1e3 - (a + b) / 2 * 1e3, not f & 0x40, (a - b) * 1e3, (d - c) * 1e3))
    h.stop()
L = np.array(L, float); print("%d packets; state seen within %.2f ms (median), write takes %.2f ms" % (len(L), np.median(L[:, 2]), np.median(L[:, 3])))
for lo in np.arange(19.5, 25.5, .4):
    q = L[(L[:, 0] >= lo) & (L[:, 0] < lo + .4)]
    if len(q): print("written %.1f to %.1f ms into the payload: %2d of %2d right (%.0f %%)" % (lo, lo + .4, q[:, 1].sum(), len(q), 100 * q[:, 1].mean()))
