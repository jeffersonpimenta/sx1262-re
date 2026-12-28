"""With the antenna switch left alone (bit 6 set): DIO1 against the reconstructed tone (which bit is it?), and pin mode 7 again."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp14_phases import halves
from exp15_complex import F0
from exp16_bits import frame
def tonefit(z, fs, f0):
    """unit phasor of the tone from the signs, tracked with short blocks"""
    n = np.arange(len(z)); F = np.fft.fft(z * np.hanning(len(z)), 1 << 18); f = np.fft.fftfreq(1 << 18, 1 / fs); m = np.abs(f - f0) < 8e3; f1 = f[m][np.argmax(np.abs(F[m]))]
    b = z * np.exp(-2j * np.pi * f1 / fs * n); L = 65; s = np.convolve(b, np.hanning(L), "same"); return s / np.abs(s) * np.exp(2j * np.pi * f1 / fs * n)
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
    for g in (20, 30, 40):
        h.stop(); h.tx(F0 + 63.3e3, g); H = np.zeros((2, 2, 24)); 
        for _ in range(8):
            d, f = r.logic(131072, 0x587, 0x44); w, c, fs = frame(d, f); u = tonefit(w[:, 0] + 1j * w[:, 1], fs, 60e3)[40:-40]; w = w[40:-40]
            for ch, x in enumerate((u.real, u.imag)):
                k = np.clip(((x + 1) * 12).astype(int), 0, 23)
                for j in (0, 1): H[j, ch] += np.bincount(k, w[:, 2 * j + ch] > 0, 24)
                if ch == 0: N = np.bincount(k, minlength=24)
        for j, name in ((0, "MISO"), (1, "DIO1")):
            tot = []
        n = np.maximum(1, H * 0 + 1)
        # share of ones against the tone value from -1 to +1
        T = np.zeros((2, 24)); 
        for ch in (0, 1): pass
        cnt = np.arcsin(np.clip(np.linspace(-1, 1, 25), -1, 1)); exp = np.diff(cnt) / np.pi * 8 * len(w)
        print("gain %d, share of ones in 24 bins of the tone value" % g)
        for j, name in ((0, "MISO"), (1, "DIO1")):
            for ch in (0, 1): print("  %s %s" % (name, "IQ"[ch]), " ".join("%3d" % min(99, round(100 * a / b)) for a, b in zip(H[j, ch], exp)))
    for mode in (0x47, 0x57, 0x67, 0x49, 0x48, 0x4B):
        for tone in (None, 63.3e3, 163.3e3):
            h.stop()
            if tone: h.tx(F0 + tone, 30)
            d, f = r.logic(131072, 0x587, mode); o = []
            for p in range(3):
                x = d[:, p].astype(float)
                if x.min() == x.max(): continue
                P = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x)))) ** 2; q = np.fft.rfftfreq(len(x), 1 / f); s = []
                for a, b in ((2e4, 1e5), (1e5, 5e5), (5e5, 1e6), (1e6, 3e6), (3e6, 8e6)): m = np.flatnonzero((q >= a) & (q < b)); k = m[np.argmax(P[m])]; s.append("%.0f:%d@%.0fk" % (10 * np.log10(P[m].mean()), P[k] / np.median(P[m]), q[k] / 1e3))
                o.append(("DIO1", "BUSY", "MISO")[p] + " " + " ".join(s))
            print("%02x tone %s | %s" % (mode, tone, " | ".join(o)))
