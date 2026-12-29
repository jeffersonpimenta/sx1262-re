"""The processor of the radio modulates its own carrier: a square wave between two frequencies, written by our code to 0x088d (variant 1) or to 0x088d and 0x088e (variant 2), with half
periods down to 8 clocks. How well does the synthesizer follow at each rate? The HackRF measures the phase swing at the modulation frequency; expected for an ideal synthesizer:
(4/pi) * deviation / rate. -9 dBm, 924 MHz, bursts of 30 ms, ended by the ESP32 whatever the code does (firmware command K)."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
import patch
from asm816 import *
W0 = round(924e6 * 2**25 / 32e6) & ~0xFFFF | 0x8000; F0 = W0 * 32e6 / 2**25; FS = 8e6; LO = F0 - 1.6e6; D = 0x78; DEV = D * 256 * 32e6 / 2**25
def fm(h, two, ms=20):
    n = round(ms * 1e-3 * 16e6 / (2 * h)); s = lambda r: [st(r, 0, 1)] + ([st("r2", 0, 2)] if two else []); k = 1 + two
    return [ptr(0, 0x088C), imm("move", "i1l", 0x80 + D), imm("move", "i1h", 0x80 - D), imm("move", "r2", 0), imm("move", "r0", n & 255), imm("move", "r1", n >> 8),
            "L:", s("i1l"), [NOP] * (h - k), s("i1h"), [NOP] * (h - k - 3), reg("dec", "r0", "r0"), reg("decc", "r1", "r1"), j("c1", "L"), imm("move", "i1l", 0x80), st("i1l", 0, 1), st("r2", 0, 2), ret()]
def record(h, fn, sec=.42):
    o = {}; t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(sec * FS), 24, 20))); t.start(); time.sleep(.28); s = fn(); t.join(); return o["z"], s
def carrier(z):
    """the burst moved to 0 Hz, +/-1.4 MHz wide, at 4 MSa/s"""
    p = np.add.reduceat(np.abs(z) ** 2, np.arange(0, len(z), 800)); on = np.flatnonzero(p > (np.percentile(p, 20) * p.max()) ** .5)
    if len(on) < 20: raise RuntimeError("no burst seen")
    z = z[on[0] * 800:on[-1] * 800]; Z = np.fft.fft(z); f = np.fft.fftfreq(len(z), 1 / FS) + LO - F0; Z[np.abs(f) > 1.4e6] = 0; return np.fft.ifft(Z) * np.exp(2j * np.pi * (LO - F0) / FS * np.arange(len(z))), len(z) / FS
if __name__ == "__main__":
    with SX() as r, HackRF(fs=FS, bw=5000000) as h:
        r.cmd("N", 0); r.init(924e6); r.cmd("f", 8000000); print("deviation +/-%.1f kHz around %.3f MHz" % (DEV / 1e3, F0 / 1e6))
        for hc in (160, 80, 40, 20, 10, 8):
            for two in (0, 1):
                patch.load(r, commands(None, fm(hc, two)), run=False); r.tx_setup(924e6); r.wr(0x88B, *W0.to_bytes(4, "big")); r.freq(F0); z, s = record(h, lambda: r.cmd("K", "30000/D1/9A00")); y, T = carrier(z)
                a = int(.003 * FS); b = int(.018 * FS); ph = np.unwrap(np.angle(y[a:b])); n = np.arange(b - a); ph -= np.polyval(np.polyfit(n, ph, 1), n); rate = 16e6 / 2 / hc; w = np.hanning(b - a)
                amp = lambda f: 2 * np.abs(np.sum(ph * w * np.exp(-2j * np.pi * f / FS * n))) / w.sum()
                # the radio's crystal and the HackRF's differ by ppm: take the largest within 60 Hz
                m = max(amp(rate + d) for d in np.arange(-60, 61, 15)); no = np.median([amp(rate * 1.13 + d) for d in np.arange(-3000, 3001, 500)]); ideal = 4 / np.pi * DEV / rate
                print("%6.0f kHz = %4.2f M changes/s, registers %d: swing %.4f rad, ideal %.4f, ratio %5.1f dB, noise %.4f | on air %.1f ms, %s" % (rate / 1e3, 2 * rate / 1e6, 1 + two, m, ideal, 20 * np.log10(m / ideal), no, T * 1e3, s), flush=True)
        r.init(); print("status %02x errors %04x" % (r.status(), r.errors()))
