"""Weak signals: linear I/Q (iq.py lin) against the one bit stream, same SF7 125 kHz LoRa symbols at falling levels, interleaved, same demodulator.
Known block for timing and offset, then each symbol alone (as exp27). Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
import iq
F0 = 916e6; BW = 125e3; FT = 4e6; FS = 25e4; M = 128; rng = np.random.default_rng(3); sym = rng.integers(0, M, 32)
def chirps(sym, fs):
    n = int(M * fs / BW); t = np.arange(n) / fs; T = M / BW; o = []
    for s in sym: ph = 2 * np.pi * ((s * BW / M - BW / 2) * t + BW / T * t * t / 2 - np.where(t >= (M - s) / BW, BW * (t - (M - s) / BW), 0)); o.append(np.exp(1j * ph))
    return np.concatenate(o)
def errors(z):
    n = int(M * FS / BW); P = n * len(sym); R = np.conj(np.fft.fft(chirps(sym, FS))); t = np.arange(P) / FS; x = z[P:2 * P]; g = np.arange(-4.8e3, -2.4e3, FS / P); c = [np.abs(np.fft.ifft(np.fft.fft(x * np.exp(-2j * np.pi * f * t)) * R)) for f in g]; i = int(np.argmax([v.max() for v in c])); lag = int(np.argmax(c[i])); f1 = g[i]
    y = z * np.exp(-2j * np.pi * f1 * np.arange(len(z)) / FS); k = int((len(z) - P - lag) / (n * (1 - f1 / F0))) - 1; a = np.round(P + lag + np.arange(k) * n * (1 - f1 / F0)).astype(int); y = y[a[:, None] + np.arange(n)] * np.conj(chirps([0], FS)); Y = np.abs(np.fft.fft(y, axis=1)); m = Y[:, :M] ** 2 + Y[:, -M:] ** 2; return int((m.argmax(1) != np.resize(sym, k)).sum()), k
w = chirps(sym, FT); LV = [0, -10, -15, -20, -25, -30, -35, None]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000)
    for dB in LV:
        h.stop()
        if dB is not None: h.tx(F0, 20, w * .95 * 10 ** (dB / 20))
        o = []
        for name, f in (("one bit", lambda: iq.receive(r, F0, 250e3, 200000)[0]), ("linear", lambda: iq.receive_linear(r, F0, 200000)[0]), ("linear, more digital gain", lambda: iq.receive_linear(r, F0, 200000, shift=6)[0]), ("linear, normal gain mode", None)):
            if f is None: continue
            z = f(); e, k = errors(z); o.append("%s %d of %d (%.1f %%), peak %.2f" % (name, e, k, 100 * e / k, np.abs(z.view(float)).max()))
        print("digital level %s dB: " % dB + " | ".join(o), flush=True)
    h.stop()
