"""exp56 again, with the receiver renewed before every flip, because one flip from 0x06b0 on stopped reception for good even after it was restored.
For each writable bit: packets within three periods after flip and restore, 2 tries; controls in between. Candidates (2 of 2) are repeated 10 times."""
import sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup
from exp56_core import irq, fresh, comes, flip
lo, hi = int(sys.argv[1], 16), int(sys.argv[2], 16)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load("../captures/fsk_packet.npy"), np.zeros(40000)]; per = len(w) / 4e6; h.tx(F0, 20, w); t0 = time.time(); C = []; two = []; none = 0; n = 0; a = lo
    def one(q):
        fresh(r)
        if q: flip(r, *q)
        return comes(r, 1.6 * per)
    fresh(r); W = [(a, k) for a in range(lo, hi) for k in range(8) if flip(r, a, k)]
    for i, q in enumerate(W):
        if i % 6 == 0: C.append(one(None))
        x = one(q) and one(q); n += 1
        if x: two.append(q)
        if time.time() - t0 > 40: print("stopped at %03x bit %d for time" % q); break
    print("%d of %d bits in %.0f s; control %d of %d; came twice: %s" % (n, len(W), time.time() - t0, sum(C), len(C), " ".join("%03x.%d" % q for q in two)), flush=True)
    for q in [None] + two[:8]: print("  control   " if q is None else "  %03x bit %d" % q, "%d of 10" % sum(one(q) for _ in range(10)), flush=True)
    h.stop()
