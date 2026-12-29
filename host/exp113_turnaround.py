"""Is the 5.3 ms between RxDone and the answer of the repeater (exp112) the start time of the crystal oscillator that SetDio3AsTcxoCtrl asks for (5 ms so far)? The same measurement with shorter times."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import FILE
import patch
from exp111_repeater import F, FS, M, setup
from exp112_repeater_loop import AIR, build
y = np.load(FILE); w = np.r_[y, np.zeros(400000)]; W = build()
with SX() as r, HackRF(fs=FS) as h:
    r.cmd("N", 0); r.cmd("f", 8000000)
    for ticks in (320, 128, 64, 32, 8, 320):      # of 15.625 us
        r.init(F); r.x(0x97, 2, *ticks.to_bytes(3, "big")); patch.load(r, W, run=False); D = []; n = []
        for run in range(3):
            setup(r); r.wr(M, *([0] * 8)); r.wr(M + 2, 5); h.tx(F, 20, w); r.x(0x9A, 0); time.sleep(.002); r.x(2, 3, 255); r.cmd("N", 1); x, rate = r.capture(0x058B, 1, 80000); r.cmd("N", 0); h.stop()
            x = x[:, 0]; a, b = [np.flatnonzero(np.diff((x >> k & 1).astype(int)) == 1) / rate * 1e3 for k in (1, 0)]; n.append(r.rd(M + 1, 5).hex(" ")); D.append(b[0] - a[0] - AIR if len(a) and len(b) else np.nan)
        print("oscillator time %.3f ms: answer after %s ms | packets, left, -, tx events, back to receive %s | errors %04x" % (ticks / 64, np.round(D, 3), n, r.errors()), flush=True)
    r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
