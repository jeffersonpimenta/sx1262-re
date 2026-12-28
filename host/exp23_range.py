"""Tuning range, passive: ambient spectrum by the SX1262 (power register, FSK 467 kHz) against the HackRF. Nobody transmits.
Each antenna path has its own response, so the local structure is compared: values minus a running median."""
import json, time
import numpy as np
from hackrf import HackRF
from sx import SX
F = np.arange(80e6, 1100e6, 1e6); t0 = time.time(); S = np.full(len(F), np.nan); L = np.zeros(len(F), int)
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk()
    for i, f in enumerate(F):
        r.standby(); r.freq(f); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.002)
        d = r.capture(0x8BE, 1, 300)[0][:, 0]; S[i] = 10 * np.log10(np.mean(10 ** (d / -20.0))); L[i] = r.status() >> 4 & 7
        if L[i] != 5: r.init(916e6); r.cmd("f", 16000000); r.fsk()
    print("SX sweep %.0f s; not in receive at %s; errors %04x" % (time.time() - t0, [int(x / 1e6) for x in F[L != 5]][:20], r.errors()))
H = np.zeros(len(F))
with HackRF(fs=8e6, bw=7000000) as h:
    c = np.arange(83e6, 1101e6, 6e6); h.listen(c[0], 24, 20)
    for x in c:
        h.freq(x); z = h.fresh(3); n = 512; p = (np.abs(np.fft.fft(z[:len(z) // n * n].reshape(-1, n) * np.hanning(n))) ** 2).mean(0); q = x + np.fft.fftfreq(n, 1 / 8e6)
        for i in np.flatnonzero(np.abs(F - x) <= 3e6): m = np.abs(q - F[i] - .05e6 * (F[i] == x)) < 233e3; H[i] = 10 * np.log10(np.median(p[m]) if F[i] == x else p[m].mean())
print("both sweeps %.0f s" % (time.time() - t0)); np.savez("../captures/exp23.npz", F=F, S=S, H=H, L=L)
med = lambda x, k=31: np.array([np.nanmedian(x[max(0, i - k // 2):i + k // 2 + 1]) for i in range(len(x))])
s, g = S - med(S), H - med(H); print("  MHz      SX dBm   local peak   correlation with HackRF")
for a in range(80, 1100, 60):
    m = (F >= a * 1e6) & (F < (a + 60) * 1e6) & (L == 5)
    if m.sum() > 20: print("%4d-%4d  %6.1f   %5.1f        %+.2f   strongest SX %s HackRF %s" % (a, a + 60, np.median(S[m]), s[m].max(), np.corrcoef(s[m], g[m])[0, 1], (F[m][np.argsort(-s[m])[:4]] / 1e6).astype(int).tolist(), (F[m][np.argsort(-g[m])[:4]] / 1e6).astype(int).tolist()))
