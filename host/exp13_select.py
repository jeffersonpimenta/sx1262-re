"""Which registers choose the signals on the test bus? Tone at +150 kHz; every value of the candidates, for the pin modes 4 and 7."""
import collections, sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; T = 150e3; t0 = time.time()
def line(x, f, f0=T - 3.3e3):
    """share of the AC power within +/-12 kHz of the tone, and edges per microsecond"""
    x = x.astype(float); e = np.count_nonzero(np.diff(x)) / len(x) * f / 1e6
    if e == 0: return "c%d" % x[0], 0
    y = (x - x.mean()) * np.hanning(len(x)); p = np.abs(np.fft.rfft(y)) ** 2; q = np.fft.rfftfreq(len(x), 1 / f); return e, p[np.abs(q - f0) < 12e3].sum() / p[1:].sum()
def key(a):
    return tuple((v[0] if isinstance(v[0], str) else "e%d" % round(np.log2(v[0] + .02) * 1.0), "TONE" if v[1] > .15 else "tone" if v[1] > .03 else "-") for v in a)
with SX() as r, HackRF() as h:
    def start(): r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
    start(); h.tx(F0 + T, 30)
    print("mode 7 spectrum of DIO1 (32 MHz clock on MISO)")
    d, f = r.logic(131072, 0x587, 7); np.save("../captures/exp13_mode7.npy", d); x = d[:, 0].astype(float); p = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x)))) ** 2; q = np.fft.rfftfreq(len(x), 1 / f)
    for a, b in ((0, 1e5), (1e5, 2e5), (2e5, 5e5), (5e5, 1e6), (1e6, 2e6), (2e6, 4e6), (4e6, 8e6), (8e6, 16e6)):
        m = (q > a + 2e3) & (q <= b); k = np.flatnonzero(m)[np.argmax(p[m])]; print("   %5.2f-%5.2f MHz mean density %8.1f  peak %7.0fx at %.1f kHz" % (a / 1e6, b / 1e6, p[m].mean(), p[k] / np.median(p[m]), q[k] / 1e3))
    for mode in (4, 7):
        for a in (0x58C, 0x58D, 0x58E, 0x58F, 0x680):
            o = r.rd(a)[0]; g = collections.OrderedDict()
            for v in range(256):
                r.wr(a, v); d, f = r.logic(16384, 0x587, mode); g.setdefault(key([line(d[:, i], f) for i in range(3)]), []).append(v)
                if v % 32 == 31 and (r.status() >> 4 & 7) != 5: print("   lost receive near %02x" % v); start()
            r.wr(a, o); print("mode %d, %03x: %d signatures" % (mode, a, len(g)))
            for k, l in sorted(g.items(), key=lambda t: -len(t[1]))[:9]: print("     %3d  %s  %s" % (len(l), k, " ".join("%02x" % v for v in l[:14])), flush=True)
print("%.0f s" % (time.time() - t0))
