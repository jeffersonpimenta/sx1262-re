"""Check iq.py on the air. rx: HackRF tone at a known offset, for each rate and gain. tx: a two tone signal (not constant envelope), seen by the HackRF."""
import sys
import numpy as np
from hackrf import HackRF
from sx import SX
import iq
from exp28_tx import F0, FS, record, active
def spec(z, fs): n = 1 << int(np.log2(len(z))); return np.fft.fftshift(np.fft.fftfreq(n, 1 / fs)), 10 * np.log10(np.fft.fftshift(np.abs(np.fft.fft(z[:n] * np.blackman(n))) ** 2) + 1e-9)
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000)
    with HackRF() as h:
        for rate in (iq.BW if len(sys.argv) < 2 else ()):   # any argument: tx only
            h.stop(); off = rate / 8; h.tx(916e6 + off, 25); o = []
            for g in ("auto", "max"): z, st = iq.receive(r, 916e6, rate, rate * .3, g); f, P = spec(z, rate); o.append("%s %.1f kHz, %.0f dB over median" % (g, f[P.argmax()] / 1e3, P.max() - np.median(P)))
            print("rx %4.0f k/s, tone at %.1f kHz (crystals differ by about -3.5): %s | %s" % (rate / 1e3, off / 1e3, "; ".join(o), st), flush=True)
        h.stop()
    with HackRF(fs=FS) as h:
        t = np.arange(12500) / 125e3; w = np.exp(2j * np.pi * 10e3 * t) + .6 * np.exp(-2j * np.pi * 15e3 * t); iq.load(r, F0, w); z, st = record(h, lambda: r.polar_fire(iq.STEPS), vga=20); a = active(z); f, P = spec(z[a[0] + 2000:a[1] - 1000], 1e6); k = [P[np.abs(f - x - 3600) < 800].max() for x in (10e3, -15e3)]
        m = (np.abs(f) < 100e3) & (np.abs(f - 13600) > 1500) & (np.abs(f + 11400) > 1500); print("tx two tones: %s | levels differ by %.1f dB (asked 4.4), next line within 100 kHz %.1f dB below the stronger" % (st, k[0] - k[1], k[0] - P[m].max()))
