"""The noise of the converter stream does not depend on the receiver gain (exp62, exp63), so more gain before it should help weak signals (exp68).
All values of 0x08ac with the gain control at maximum: gain code 0x08c0, tone and noise in the linear stream for a weak tone. The best ones are repeated. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; N = 6000
def meas(r, v):
    r.wr(0x8AC, v); g = r.rd(0x8BF, 2); z = r.linear(N, 4, 16)[0][300:]; w = np.blackman(len(z)); F = np.abs(np.fft.fft(z * w) / w.sum()) ** 2; f = np.fft.fftfreq(len(z), 4e-6); k = np.abs(f - 36.5e3) < 1200; n = (np.abs(f) > 5e3) & (np.abs(f) < 7e4) & (np.abs(f - 36.5e3) > 4e3); return g[0], g[1], 10 * np.log10(F[k].max()), 10 * np.log10(F[n].mean())
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); h.tx(F0 + 40e3, 20, np.full(4096, .3, complex)); r.rx(); r.wr(0x89F, 4); D = {}; seen = {}
    for v in range(256):
        r.wr(0x8AC, v); b = r.rd(0x8AC)[0]; D[v] = (b, *meas(r, v))
    print("write 08ac -> bf/c0: groups of equal gain"); G = {}
    for v, (b, bf, c0, t, n) in D.items(): G.setdefault((bf, c0), []).append((v, t, n))
    for k, q in sorted(G.items(), key=lambda q: q[0][1]): a = np.array(q); print("  bf %3d c0 %3d: %3d values, first %s, tone %.1f dB (%.1f to %.1f), noise %.1f, tone over noise %.1f" % (*k, len(q), " ".join("%02x" % int(x) for x in a[:6, 0]), a[:, 1].mean(), a[:, 1].min(), a[:, 1].max(), a[:, 2].mean(), (a[:, 1] - a[:, 2]).mean()))
    best = sorted(D, key=lambda v: D[v][4] - D[v][3])[:6]; print("repeat of the best and of 94, 96:")
    for v in best + [0x94, 0x96]: x = np.array([meas(r, v)[2:] for _ in range(6)]); s = x[:, 0] - x[:, 1]; print("  %02x: tone over noise %.1f +/- %.1f dB, tone %.1f, noise %.1f" % (v, s.mean(), s.std(), x[:, 0].mean(), x[:, 1].mean()))
    r.wr(0x8AC, 0x94); r.wr(0x89F, 7); h.stop(); print("status %02x" % r.status())
