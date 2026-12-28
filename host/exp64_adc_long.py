"""8 ms of converter bits in one piece (SPI slave clocked by the radio): is it free of slips, and which clock edge is right? Tone at +100 kHz: line at 346.5 kHz."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); h.tx(F0 + 100e3, 30, np.full(4096, .95, complex)); r.rx(); r.wr(0x8AC, 0x96); r.wr(0x89F, 4)
    for mode in range(4):
        x = r.adc(mode=mode); n = len(x)
        if n < 1000: print("mode", mode, "bits", n); continue
        w = np.blackman(n); F = np.fft.rfft((x - x.mean()) * w) / w.sum(); f = np.fft.rfftfreq(n, 1 / 32e6); m = (f > 2e4) & (f < 1e6); k = np.flatnonzero(m)[np.abs(F[m]).argmax()]; fl = np.sqrt(np.median(np.abs(F[(f > 5e4) & (f < 5e5)]) ** 2))
        y = x * np.exp(-2j * np.pi * f[k] / 32e6 * np.arange(n)); y = y[:n // 6400 * 6400].reshape(-1, 6400).mean(1); ph = np.unwrap(np.angle(y)); e = ph - np.polyval(np.polyfit(np.arange(len(ph)), ph, 1), np.arange(len(ph)))
        print("mode %d: %d bits (%.2f ms), line %.2f kHz, amplitude %.4f, %.1f dB over the floor per %.0f Hz bin; phase residue %.1f deg rms in 0.2 ms blocks, largest %.1f" % (mode, n, n / 32e3, f[k] / 1e3, 2 * abs(F[k]), 20 * np.log10(abs(F[k]) / fl), 32e6 / n, np.degrees(e.std()), np.degrees(np.abs(e).max())), flush=True)
    r.wr(0x89F, 7); r.wr(0x8AC, 0x94); h.stop(); print("status %02x version %s" % (r.status(), r.rd(0x320, 15)))
