"""0x08c9/0x08ca change at each entry to receive, not with the signal: a synthesizer calibration result? Against frequency, five entries each, in shuffled order.
0x08f3: is it a free running counter, also in standby? Receive only, no transmitter used."""
import numpy as np
from sx import SX
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk()
    F = np.r_[np.arange(430e6, 480e6, 10e6), np.arange(860e6, 960e6, 5e6)]; got = {f: [] for f in F}
    for k in range(5):
        for f in np.random.default_rng(k).permutation(F): r.standby(); r.freq(f); r.rx(); got[f].append(tuple(r.rd(0x8C6, 6)) + (r.errors(),))
    print("MHz: 08c9 values | 08ca values | others constant?")
    for f in F: g = np.array(got[f]); print("%5.0f  %s | %s | c6 %s c7 %s c8 %s cb %s err %s" % (f / 1e6, g[:, 3].tolist(), g[:, 4].tolist(), *[sorted(set(g[:, c].tolist())) for c in (0, 1, 2, 5, 6)]))
    for a in (3, 4):
        w = np.mean([np.var([x[a] for x in got[f]]) for f in F]); t = np.var([x[a] for f in F for x in got[f]]); print("register %03x: variance within one frequency %.1f, over all %.1f" % (0x8C6 + a, w, t))
    r.freq(916e6)
    for name, go in (("receive", r.rx), ("standby RC", r.standby), ("standby crystal", lambda: r.x(0x80, 1))):
        go(); d, rate = r.capture(0x8F3, 1, 8000); d = d.reshape(-1); v, n = np.unique(d, return_counts=True); c = d - d.mean(); s = "constant"
        if c.any(): p = np.abs(np.fft.rfft(c * np.hanning(len(c)))) ** 2; j = int(p.argmax()); s = "strongest line %.0f Hz, %.0f x median" % (j * rate / len(d), p[j] / np.median(p))
        print("08f3 %-15s %.0f reads/s values %s | %s | first %s" % (name, rate, dict(zip(v.tolist(), n.tolist())), s, d[:40].tolist()))
