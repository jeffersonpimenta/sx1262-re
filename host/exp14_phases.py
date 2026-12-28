"""Both halves of the clock carry different signals: line strength and phase of a known tone in each half, on each pin, pin modes 4 and 7."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
def halves(d, f, clk, pins, guard):
    """samples `guard` before each falling edge (clock high) and before each rising edge (clock low); all with the same time base"""
    c = np.diff(d[:, clk].astype(int)); up, dn = np.flatnonzero(c == 1), np.flatnonzero(c == -1); dn = dn[dn > up[0]]; n = min(len(up) - 1, len(dn) - 1); up, dn = up[:n + 1], dn[:n]
    return {(p, "high"): d[dn - guard, p] * 2.0 - 1 for p in pins} | {(p, "low"): d[up[1:n + 1] - guard, p] * 2.0 - 1 for p in pins}, f * n / (up[n] - up[0])
if __name__ == "__main__":
    P = ("DIO1", "BUSY", "MISO")
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
        for mode, clk, pins, fs0 in ((4, 1, (0, 2), 16e6), (7, 2, (0, 1), 32e6)):
            for tone in (100e3, -100e3):
                h.stop(); h.tx(F0 + tone, 25); d, f = r.logic(131072, 0x587, mode); np.save("../captures/exp14_m%d_%+d.npy" % (mode, tone / 1e3), d)
                s, fs = halves(d, f, clk, pins, 1); ref = None; print("mode %d tone %+.0f kHz, clock %.2f MHz" % (mode, tone / 1e3, fs / 1e6))
                for (p, half), x in s.items():
                    n = len(x); w = np.hanning(n); F = np.fft.rfft((x - x.mean()) * w); q = np.fft.rfftfreq(n, 1 / fs); P2 = np.abs(F) ** 2
                    out = []
                    for lo, hi in ((60e3, 140e3), (120e3, 180e3), (320e3, 380e3)):   # zero IF, 250 kHz minus and plus 100 kHz
                        m = np.flatnonzero((q > lo) & (q < hi)); k = m[np.argmax(P2[m])]; out.append("%.1f kHz %5.0fx <%+4.0f" % (q[k] / 1e3, P2[k] / np.median(P2[m]), np.degrees(np.angle(F[k]))))
                    print("   %s clock %-4s ones %.3f edges/clock %.3f | %s" % (P[p], half, (x.mean() + 1) / 2, np.count_nonzero(np.diff(x)) / n, " | ".join(out)))
