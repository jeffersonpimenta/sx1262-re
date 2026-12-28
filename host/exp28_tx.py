"""First transmissions of the SX1262: lowest power, short bursts, 915 to 928 MHz. Does the carrier follow live writes to 0x088b-0x088e, without a command?"""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
F0 = 920e6; FS = 4e6; LO = F0 - 0.7e6
FIR = np.sinc((np.arange(97) - 48) / 4 * .8) * np.hamming(97); FIR /= FIR.sum()
def record(h, fn, sec=.55, lna=24, vga=24):
    """HackRF samples around a call, moved to F0, at 1 MSa/s"""
    o = {}; t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(sec * FS), lna, vga))); t.start(); time.sleep(.28); st = fn(); t.join()
    z = o["z"]; z = z * np.exp(-2j * np.pi * ((F0 - LO) / FS * np.arange(len(z)) % 1)); return np.convolve(z, FIR, "same")[::4], st
def active(z):
    """first and last sample on air, level, noise"""
    p = np.convolve(np.abs(z) ** 2, np.ones(200) / 200, "same"); n = np.percentile(p, 20); i = np.flatnonzero(p > 4 * n); return (i[0] + 100, i[-1] - 100, 10 * np.log10(np.median(p[i])), 10 * np.log10(n)) if len(i) > 1000 else None
def instf(z, w=20): return np.angle(np.convolve(z[1:] * np.conj(z[:-1]), np.ones(w), "same")) / 2 / np.pi * 1e6
if __name__ == "__main__":
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000); r.tx_setup(F0); z, st = record(h, lambda: r.burst(steps=200, rate=1e4)); a = active(z)
        if not a: raise SystemExit("burst not seen: " + st)
        f = instf(z, 200)[a[0] + 1000:a[1] - 500]; off = f.mean(); print("carrier %s | on air %.1f ms, %.1f dB over noise, offset %+.0f Hz" % (st, (a[1] - a[0]) / 1e3, a[2] - a[3], off))
        for name, dev, n in (("levels", [0, 50e3, 0, -50e3, 0, 100e3, -100e3, 0], 10), ("levels wide", [0, 200e3, 0, -200e3, 0, 300e3, -300e3, 0], 10)):
            r.tx_setup(F0); z, st = record(h, lambda: r.burst(0x88B, frf(F0 + np.tile(np.repeat(dev, n), 4)), 4, rate=1e4)); a = active(z); f = instf(z, 50)[a[0]:a[1]] - off
            print(name, st, "| on air %.1f ms, commanded kHz %s" % ((a[1] - a[0]) / 1e3, [d / 1e3 for d in dev])); print("   measured per 0.5 ms, kHz:", [round(float(np.median(f[i:i + 500])) / 1e3, 1) for i in range(0, min(len(f), 17000) - 500, 500)]); np.save("../captures/exp28_%s.npy" % name.replace(" ", "_"), z)
        print("status %02x errors %04x" % (r.status(), r.errors()))
