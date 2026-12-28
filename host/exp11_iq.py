"""0x0587 = 0x04: 16 MHz clock on BUSY, bit streams on DIO1 and MISO. Are they I and Q? HackRF tone at known offsets; the radio only receives."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; NS = 131072
def bits(d, clk=1, delay=3):
    """data columns 0 and 2 sampled some samples after each rising clock edge"""
    c = d[:, clk].astype(int); e = np.flatnonzero(np.diff(c) == 1) + delay; e = e[e < len(d)]; return d[e][:, [0, 2]].astype(float) * 2 - 1
def spec(z): z = z - z.mean(); return np.abs(np.fft.fft(z * np.hanning(len(z)))) ** 2
def peak(z, fs, lim=1e6):
    p = spec(z); f = np.fft.fftfreq(len(z), 1 / fs); m = (np.abs(f) < lim) & (np.abs(f) > 3e3); k = np.flatnonzero(m)[np.argmax(p[m])]
    im = p[np.argmin(np.abs(f + f[k]))]
    return "%+8.1f kHz %7.0fx median, image %5.1f dB" % (f[k] / 1e3, p[k] / np.median(p[m]), 10 * np.log10(p[k] / im))
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
        for tone in (None, 0, 50e3, 100e3, -50e3, -100e3, 200e3, -200e3, 400e3, None):
            h.stop()
            if tone is not None: h.tx(F0 + tone, 20)
            d, f = r.logic(NS, 0x587, 0x04)
            if tone in (None, 0): np.save("../captures/exp11_%s.npy" % tone, d)
            b = bits(d); fs = f * len(b) / len(d)
            print("tone %-9s clock %.3f MHz  I+jQ %s | I alone %s | Q alone %s" % (tone, fs / 1e6, peak(b[:, 0] + 1j * b[:, 1], fs), peak(b[:, 0] + 0j, fs)[:26], peak(b[:, 1] + 0j, fs)[:26]))
        print("status %02x" % r.status())
