"""LoRa symbols (SF7 and SF10, 125 kHz) demodulated in software from the one bit I/Q, against level. The HackRF repeats a known block, amplifier off.
The known block gives timing and carrier offset once per capture; each symbol is then decided on its own among 2^SF."""
import numpy as np
from hackrf import HackRF
from sx import SX
import sys
LEVELS = [None if x == "off" else float(x) for x in sys.argv[2:]] or [0, -10, -20, -30, None]; ONLY = int(sys.argv[1]) if len(sys.argv) > 1 else 0
F0 = 916e6; BW = 125e3; FT = 4e6; FS = 5e5; rng = np.random.default_rng(3)
def chirps(sym, sf, fs):
    M = 1 << sf; n = int(M * fs / BW); t = np.arange(n) / fs; T = M / BW; o = []
    for s in sym: f0 = s * BW / M; tw = (M - s) / BW; ph = 2 * np.pi * ((f0 - BW / 2) * t + BW / T * t * t / 2 - np.where(t >= tw, BW * (t - tw), 0)); o.append(np.exp(1j * ph))
    return np.concatenate(o)
def errors(z, sym, sf):
    M = 1 << sf; n = int(M * FS / BW); P = n * len(sym); R = np.conj(np.fft.fft(chirps(sym, sf, FS))); t = np.arange(P) / FS; x = z[P:2 * P]
    g = np.arange(-4.5e3, -2.5e3, FS / P); c = [np.abs(np.fft.ifft(np.fft.fft(x * np.exp(-2j * np.pi * f * t)) * R)) for f in g]; i = int(np.argmax([v.max() for v in c])); lag = int(np.argmax(c[i])); f1 = g[i]
    ppm = -f1 / F0                                        # both the carrier and the sample clock come from the same crystals
    y = z * np.exp(-2j * np.pi * f1 * np.arange(len(z)) / FS); k = int((len(z) - P - lag) / (n * (1 + ppm))) - 1; a = np.round(P + lag + np.arange(k) * n * (1 + ppm)).astype(int)
    y = y[a[:, None] + np.arange(n)] * np.conj(chirps([0], sf, FS)); Y = np.abs(np.fft.fft(y, axis=1)) ** 2
    m = Y[:, :M] + Y[:, -M:]; d = m.argmax(1); r = np.resize(sym, k); return int((d != r).sum()), k, f1
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(bw=0x0A); r.wr(0x8AC, 0x96); r.rx()
    base = 10 * np.log10(np.mean(10 ** (r.capture(0x8BE, 1, 4000)[0] / -20.0))); print("noise in 234 kHz: %.1f dBm" % base)
    for sf, nsym in ((7, 32), (10, 4)):
        if ONLY and sf != ONLY: continue
        sym = rng.integers(0, 1 << sf, nsym); w = chirps(sym, sf, FT)
        for dB in LEVELS:
            h.stop()
            if dB is not None: h.tx(F0, 20, w * 10 ** (dB / 20) * .95)
            pw = 10 * np.log10(np.mean(10 ** (r.capture(0x8BE, 1, 8000)[0] / -20.0))); z, st = r.stream(int(FS * 1.6), 32); e, k, f1 = errors(z, sym, sf)
            s = 10 * np.log10(max(10 ** (pw / 10) - 10 ** (base / 10), 1e-20)); print("SF%d, digital level %s dB: %.1f dBm total, signal %s, symbol errors %d of %d (%.1f %%)" % (sf, dB, pw, "%.0f dBm" % s if pw > base + .3 else "below noise", e, k, 100 * e / k), "lost" if "lost=0" not in st else "", flush=True)
