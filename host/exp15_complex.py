"""I/Q from pin mode 4: MISO with clock high and low as I and Q. Frequency sign, image rejection, linearity of frequency; and is DIO1 a second bit?"""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp14_phases import halves
F0 = 916e6; NS = 131072; out = []
def cspec(z, fs):
    F = np.abs(np.fft.fft((z - z.mean()) * np.hanning(len(z)))) ** 2; return np.fft.fftfreq(len(z), 1 / fs), F
def report(z, fs):
    q, p = cspec(z, fs); m = (np.abs(q) > 5e3) & (np.abs(q) < 1.5e6); k = np.flatnonzero(m)[np.argmax(p[m])]
    near = lambda f0: p[np.abs(q - f0) < 2.5e3].sum()
    band = (np.abs(q) < 233e3) & (np.abs(q - q[k]) > 5e3)
    return q[k], 10 * np.log10(near(q[k]) / near(-q[k])), 10 * np.log10(near(q[k]) / p[band].sum())
def parts(d, f):
    s, fs = halves(d, f, 1, (0, 2), 1); return s[2, "high"], s[2, "low"], s[0, "high"], s[0, "low"], fs
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
        for tone in (-220e3, -150e3, -80e3, -30e3, 30e3, 80e3, 150e3, 220e3):
            h.stop(); h.tx(F0 + tone, 25); d, f = r.logic(NS, 0x587, 4); I, Q, a, b, fs = parts(d, f); fr, ir, snr = report(I + 1j * Q, fs); out.append((tone, fr))
            # second bit as two's complement: value = -2*sign + bit; as sign and magnitude: sign * (1 + 2*bit)
            two = lambda s, m: -2 * (s > 0) + (m > 0) + .5; sm = lambda s, m: s * (2 + m)
            alt = [report(x + 1j * y, fs) for x, y in ((two(I, a), two(Q, b)), (two(I, -a), two(Q, -b)), (sm(I, a), sm(Q, b)), (a, b))]
            print("tone %+5.0f kHz -> %+8.2f kHz, image %5.1f dB, tone/rest in band %5.1f dB | with DIO1: twos %5.1f, inverted %5.1f, sign-mag %5.1f, DIO1 alone %5.1f" % (tone / 1e3, fr / 1e3, ir, snr, *[x[2] for x in alt]), "ones of DIO1 when I>0 %.2f, I<0 %.2f" % ((a[I > 0] > 0).mean(), (a[I < 0] > 0).mean()))
        h.stop(); d, f = r.logic(NS, 0x587, 4); I, Q, a, b, fs = parts(d, f); q, p = cspec(I + 1j * Q, fs)
        e = np.arange(-600e3, 601e3, 50e3); print("noise spectrum, dB per 50 kHz from -600 kHz:", np.round([10 * np.log10(p[(q >= x) & (q < x + 50e3)].mean()) - 10 * np.log10(p[np.abs(q) < 200e3].mean()) for x in e[:-1]], 1).tolist())
        g = np.flatnonzero(np.diff(I)); print("gaps between changes of I, in clocks, mod 8:", np.bincount(np.diff(g) % 8, minlength=8).tolist(), " mod 16:", np.bincount(np.diff(g) % 16, minlength=16).tolist(), "smallest", int(np.diff(g).min()))
    t, x = np.array(out).T; c = np.polyfit(t, x, 1); print("fit: measured = %.4f * tone %+.0f Hz, residual %.0f Hz" % (*c, np.std(x - np.polyval(c, t))))
