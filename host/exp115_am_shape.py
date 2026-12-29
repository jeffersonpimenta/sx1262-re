"""Shape of one period of exp114 at 20 kHz (power code switched each 25 us), folded over the burst: level and phase against time. Same with the codes 6 and 12, and with a step of 1 dB."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
import patch
import exp114_core_am as E
from asm816 import *
from exp109_core_fm import FS, F0, record, carrier
with SX() as r, HackRF(fs=FS) as h:
    r.cmd("N", 0); r.init(F0); r.cmd("f", 8000000)
    for lo, hi in ((0, 6), (6, 12), (5, 6), (0, 1)):
        E.LOW, E.HIGH = lo, hi; patch.load(r, commands(None, E.am(400, 0x80)), run=False); r.tx_setup(F0); z, s = record(h, lambda: r.cmd("K", "30000/D1/9A00")); y, T = carrier(z); y = y[int(.003 * FS):int(.018 * FS)]
        P = 800 / 16e6 * FS; n = np.arange(len(y)); w = np.hanning(len(y)); a = np.abs(y) ** 2; d = np.arange(-1, 1.01, .05); f = d[np.argmax([abs(np.sum((a - a.mean()) * w * np.exp(-2j * np.pi * (20000 + x) / FS * n))) for x in d])] + 20000
        ph = np.unwrap(np.angle(y)); ph -= np.polyval(np.polyfit(n, ph, 1), n); k = (n * f / FS % 1 * 50).astype(int); L = np.array([10 * np.log10(np.mean(a[k == i])) for i in range(50)]); Q = np.array([np.mean(ph[k == i]) for i in range(50)])
        c = int(np.argmax(np.diff(np.r_[L, L[0]]))) + 1; L = np.roll(L, 2 - c); Q = np.roll(Q, 2 - c); print("codes %d and %d, us 0 to 50 in steps of 1:" % (lo, hi)); print("  level dB", (L - L[15]).round(1).tolist()); print("  phase rad", (Q - Q[15]).round(2).tolist(), flush=True)
    r.init()
