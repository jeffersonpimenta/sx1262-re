"""Is DIO1 at 0x0587 = 0x47 only one part of the converter word? Complex amplitude of a strong tone (offset +100 kHz, line at 346 kHz) and noise near it, for each pin
and each half of the clock, relative to DIO1 in the high half; and the best weighted sum of them. Gain fixed at the maximum, also boosted. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp61_adc_bits import F0
N = 33000; FL = 346.5e3
def columns(d, fs):
    c = d[:, 2].astype(int); up = np.flatnonzero(np.diff(c) == 1) + 1; dn = np.flatnonzero(np.diff(c) == -1) + 1; dn = dn[dn > up[0]]; n = min(len(up), len(dn), N)
    return np.stack([d[np.minimum(e[:n] + 1, len(d) - 1), p] * 1. for p in (0, 1) for e in (up, dn)], 1)
NAME = ["DIO1 high", "DIO1 low", "BUSY high", "BUSY low"]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); h.tx(F0 + 100e3, 30, np.full(4096, .95, complex))
    for label, regs in (("maximum", [(0x89F, 4)]), ("maximum, boosted", [(0x8AC, 0x96), (0x89F, 4)]), ("automatic", [])):
        r.standby(); r.wr(0x89F, 7); r.wr(0x8AC, 0x94); r.rx(); [r.wr(*q) for q in regs]; T = []; R = np.zeros((4, 4), complex); mean = 0; w = np.blackman(N); f = np.fft.fftfreq(N, 1 / 32e6)
        for _ in range(12):
            c = columns(*r.logic(131072, 0x587, 0x47)); c = c[:N]; mean = mean + c.mean(0) / 12; F = np.fft.fft((c - c.mean(0)) * w[:len(c), None], N, axis=0) / w.sum(); m = np.abs(f - FL) < 6e3; k = np.flatnonzero(m)[np.abs(F[m, 0]).argmax()]; T.append(F[k]); g = (np.abs(f - FL) > 2e4) & (np.abs(f - FL) < 1.5e5); X = F[g]; R += X.T @ X.conj() / g.sum() / 12
        T = np.array(T); ph = T * np.exp(-1j * np.angle(T[:, :1])); a = ph.mean(0); s = np.sqrt(np.real(np.diag(R))); print("gain %s, code %d" % (label, r.rd(0x8C0)[0]))
        for i, n in enumerate(NAME): print("   %-9s high %.3f of the time | tone %.5f at %4.0f deg, spread %.5f | noise %.5f | tone over noise %5.1f dB" % (n, mean[i], abs(a[i]), np.degrees(np.angle(a[i])), ph[:, i].std(), s[i], 20 * np.log10(abs(a[i]) / s[i] + 1e-9)))
        q = np.linalg.pinv(R) @ a; print("   best sum: %.1f dB; weights %s" % (10 * np.log10(np.real(np.conj(a) @ q)), np.round(q / np.abs(q).max(), 2)), flush=True)
    r.wr(0x89F, 7); r.wr(0x8AC, 0x94); h.stop()
