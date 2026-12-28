"""Test bus 0x47: is the fast stream on DIO1 the raw output of a sigma-delta converter? Then the low-pass filtered bits contain the received tone, at the right
frequency, with an amplitude that follows the level. Bits taken at both halves of the 32 MHz clock on MISO. Gain fixed, so that levels can be compared. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
def bits(d, fs):
    """DIO1 in the middle of the high and of the low half of the MISO clock; bit rate"""
    c = d[:, 2].astype(int); up = np.flatnonzero(np.diff(c) == 1) + 1; dn = np.flatnonzero(np.diff(c) == -1) + 1; n = np.arange(len(up)); p = np.polyfit(n, up, 1) if len(up) > 9 else (3.7, 0); return d[np.minimum(up + 1, len(d) - 1), 0] * 2. - 1, d[np.minimum(dn + 1, len(d) - 1), 0] * 2. - 1, len(up) / len(d) * fs
def spec(x, fs): x = x - x.mean(); w = np.blackman(len(x)); P = np.abs(np.fft.fft(x * w)) ** 2 / (w ** 2).sum() / fs; f = np.fft.fftfreq(len(x), 1 / fs); return f, P
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0)
        for tone, g, dB in ((None, 0, 0), (100e3, 30, -20), (100e3, 30, -10), (100e3, 30, 0), (-100e3, 30, 0), (200e3, 30, 0), (400e3, 30, 0), (-700e3, 30, 0)):
            h.stop()
            if tone is not None: h.tx(F0 + tone, g, np.full(4096, .95 * 10 ** (dB / 20), complex))
            r.standby(); r.rx(); S = {}; k = 0
            for _ in range(5):
                d, fs = r.logic(131072, 0x587, 0x47); a, b, br = bits(d, fs); n = min(len(a), len(b), 33000); a, b = a[:n], b[:n]
                for name, x in (("high", a), ("low", b), ("high+j low", a + 1j * b)): f, P = spec(x, br); S[name] = S.get(name, 0) + P / 5
            o = []
            for name, P in S.items():
                m = np.abs(f) < 3e6; q = np.where(m & (np.abs(f) > 15e3), P, 0); i = q.argmax(); sh = [10 * np.log10(np.median(P[(np.abs(f) > lo) & (np.abs(f) < hi)])) for lo, hi in ((5e4, 4e5), (1e6, 2e6), (4e6, 6e6), (1e7, 1.5e7))]; o.append("%s: line %+.0f kHz %.0f dB | noise %s" % (name, f[i] / 1e3, 10 * np.log10(q[i]) - sh[0], " ".join("%.0f" % x for x in sh)))
            print("tone %s kHz %+d dB, bit rate %.2f M/s: " % (None if tone is None else tone / 1e3, dB, br / 1e6) + " || ".join(o), flush=True)
        h.stop()
