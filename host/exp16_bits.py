"""What do the four bits at 1 MSa/s look like, sample by sample? Slow tone, several levels; and bandwidth dependence of the sample rate."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp15_complex import parts, F0
def frame(d, f):
    I, Q, a, b, fs = parts(d, f); w = np.stack([I, Q, a, b], 1); c = np.zeros(16)
    for col in w.T: g = np.flatnonzero(np.diff(col)) % 16; c += np.bincount(g, minlength=16)
    k = int(np.argmax(c)); return w[(k + 8) % 16::16], c, fs / 16
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
        for g in (0, 15, 30, 40):
            h.stop(); h.tx(F0 + 23.3e3, g); rs = r.rssi(); d, f = r.logic(65536, 0x587, 4); w, c, fs = frame(d, f); s = lambda x: "".join("#" if v > 0 else "." for v in x[:120])
            print("gain %d rssi %.1f, sample clock %.3f MHz, share of changes at one phase %.3f" % (g, rs, fs / 1e6, c.max() / c.sum()))
            for n, i in (("I ", 0), ("Q ", 1), ("d+", 2), ("d-", 3)): print("  ", n, s(w[:, i]))
        for name, bw in (("467", 9), ("234", 10), ("117", 11), ("58", 12), ("29", 13), ("312", 25 - 8), ("156", 0x12)):
            r.standby(); r.fsk(bw=bw); r.rx(); d, f = r.logic(65536, 0x587, 4); I, Q, a, b, fs = parts(d, f); g = np.diff(np.flatnonzero(np.diff(I))); g2 = np.diff(np.flatnonzero(np.diff(a)))
            print("bandwidth %s: clock %.2f MHz, common step I %s, DIO1 %s, status %02x" % (name, fs / 1e6, np.gcd.reduce(g) if len(g) else "-", np.gcd.reduce(g2) if len(g2) else "-", r.status()))
