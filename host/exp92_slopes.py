"""What do SF13 to SF15 and bandwidth code 7 really send (exp91)? Chirp slope and symbol length from the preamble. Prediction if SF13 is a true spreading factor: half the
slope and twice the symbol of SF12 (61.0 -> 30.5 MHz/s, 8.19 -> 16.38 ms at 500 kHz). -9 dBm, 921 MHz, at most 150 ms each."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
F = 921e6; LO = 920.4e6; FS = 4e6
def send(r, h, sf, bw):
    r.tx_setup(F); r.x(0x8A, 1); r.x(0x8B, sf, bw, 1, 0); r.x(0x8C, 0, 12, 0, 4, 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, 1, 2, 3, 4); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); o = {}
    t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.42 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x25, 0x80); time.sleep(.17); r.standby(); t.join(); return o["z"]
def slope(z):
    """ridge of the spectrogram: slope in MHz/s, time between equal frequencies in ms"""
    n = np.arange(len(z)); z = z * np.exp(-2j * np.pi * (F - LO) / FS * n); B = 512; H = 256; k = (len(z) - B) // H; X = np.lib.stride_tricks.sliding_window_view(z, B)[::H][:k]; S = np.abs(np.fft.fft(X * np.hanning(B), 2048, axis=1)); f = np.fft.fftfreq(2048, 1 / FS); S[:, np.abs(f) > 3.2e5] = 0; r_ = S.max(1); on = np.flatnonzero(r_ > 5 * np.median(r_)); a = on[0] + 4; g = f[S.argmax(1)][a:on[-1]]; g = g[:int(.9 * len(g))]; dt = H / FS; d = np.diff(g); w = 24; s = [np.polyfit(np.arange(w) * dt, g[i:i + w], 1)[0] for i in range(0, len(g) - w, w // 2) if np.abs(d[i:i + w - 1]).max() < 4e4]; wr = np.flatnonzero(d < -2e5) * dt * 1e3; return np.median(s) / 1e6 if s else np.nan, len(s), np.diff(wr)[:8]
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000)
    for sf, bw, kHz in ((10, 6, 500), (11, 6, 500), (12, 6, 500), (13, 6, 500), (14, 6, 500), (15, 6, 500), (9, 5, 250), (9, 6, 500), (9, 7, 0), (10, 7, 0)):
        s, k, w = slope(send(r, h, sf, bw)); T = 2**sf / (kHz * 1e3) if kHz else 0; print("SF%d code %d: slope %.1f MHz/s (%d pieces)%s | time between jumps down, ms: %s%s" % (sf, bw, s, k, ", expected %.1f" % (kHz * 1e3 / T / 1e6) if kHz else "", np.round(w, 2).tolist(), " (expected %.2f)" % (T * 1e3) if kHz else ""), flush=True)
