"""With the gain fixed (exp40) the word on the test bus gets small. Is DIO1 then a useful second bit? Share of ones of MISO and DIO1 against the value of the
received tone (-1 to 1, 12 bins, I and Q together), for gain settings and tone levels. A useful bit is a clean function of the tone value. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp16_bits import frame
F0 = 916e6
def tonefit(z, fs, f0):
    n = np.arange(len(z)); F = np.fft.fft(z * np.hanning(len(z)), 1 << 18); f = np.fft.fftfreq(1 << 18, 1 / fs); m = np.abs(f - f0) < 8e3; f1 = f[m][np.argmax(np.abs(F[m]))]
    b = z * np.exp(-2j * np.pi * f1 / fs * n); s = np.convolve(b, np.hanning(65), "same"); return s / np.abs(s) * np.exp(2j * np.pi * f1 / fs * n)
def info(k, x):
    """mutual information in bits between tone bin and pin"""
    p = np.array([[np.sum((k == i) & (x == v)) for v in (0, 1)] for i in range(12)], float); p /= p.sum(); q = p.sum(1, keepdims=True) * p.sum(0, keepdims=True); m = p > 0; return (p[m] * np.log2(p[m] / q[m])).sum()
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk()
        for name, reg, val in (("automatic", 0x89F, 7), ("minimum", 0x89F, 0), ("maximum", 0x89F, 4), ("lower target", 0x89C, 2)):
            for g, dB in ((20, -20), (20, 0), (30, 0), (40, 0)):
                h.stop(); h.tx(F0 + 63.3e3, g, np.full(4096, .95 * 10 ** (dB / 20), complex)); r.standby(); r.rx(); o = r.rd(reg)[0]; r.wr(reg, val); c0 = r.rd(0x8BE, 3); K = []; M = []; D = []
                for _ in range(3):
                    d, f = r.logic(131072, 0x587, 0x44); w, _, fs = frame(d, f); u = tonefit(w[:, 0] + 1j * w[:, 1], fs, 60e3)[40:-40]; w = w[40:-40]
                    for ch, x in enumerate((u.real, u.imag)): K.append(np.clip(((x + 1) * 6).astype(int), 0, 11)); M.append(w[:, ch] > 0); D.append(w[:, 2 + ch] > 0)
                r.wr(reg, o); K, M, D = map(np.concatenate, (K, M, D)); sh = lambda x: " ".join("%3d" % (100 * x[K == i].mean() if (K == i).any() else -1) for i in range(12))
                neg = K < 6; print("%-12s tone %d%+d dB, be/c0 %3d/%-3d MISO %s (%.2f bit) | DIO1 %s (%.2f bit)" % (name, g, dB, c0[0], c0[2], sh(M), info(K, M), sh(D), info(K, D)), flush=True)
        h.stop()
