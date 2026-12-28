"""Raw converter bits against the one bit I/Q: two tones 20 dB apart (+40 and +65 kHz). Prediction written before the run: a limiter makes a false line at 2 f1 - f2
(+15 kHz) about as strong as the weak tone; the converter bits, filtered, do not. Also a sweep of the level for linearity. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6; FT = 4e6; D = 3.5e3
def adc_iq(x, fc=250e3, dec=32):
    """converter bits to complex baseband at 1 MSa/s"""
    n = np.arange(len(x)); z = x * np.exp(-2j * np.pi * fc / 32e6 * n); h = np.sinc((np.arange(1025) - 512) * 2 * 240e3 / 32e6) * np.blackman(1025); h /= h.sum(); L = 1 << 19; Z = np.fft.ifft(np.fft.fft(z, L) * np.fft.fft(h, L))[1024:len(x)]; return Z[::dec]
def line(z, fs, f): w = np.blackman(len(z)); w = w / w.sum(); n = np.arange(len(z)); return max(20 * np.log10(abs((z * w * np.exp(-2j * np.pi * (f + e) / fs * n)).sum()) + 1e-12) for e in np.arange(-600, 601, 30))
if __name__ == "__main__":
    t = np.arange(160000) / FT; F1, F2 = 40e3, 65e3
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0)
        for dB in (None, -20, -30):
            w = np.exp(2j * np.pi * F1 * t) * .85 + (0 if dB is None else .85 * 10 ** (dB / 20) * np.exp(2j * np.pi * F2 * t)); h.stop(); h.tx(F0, 34, w); r.standby(); r.rx(); z1 = r.stream(8192, 16)[0]; r.wr(0x8AC, 0x96); r.wr(0x89F, 4); x = np.mean([[line(adc_iq(r.adc(mode=1)), 1e6, f - D) for f in (F1, F2, 2 * F1 - F2, -90e3)] for _ in range(4)], 0); r.wr(0x89F, 7); r.wr(0x8AC, 0x94)
            y = [line(z1, 1e6, f - D) for f in (F1, F2, 2 * F1 - F2, -90e3)]
            for n, q in (("one bit I/Q", y), ("converter  ", x)): print("second tone %s dB, %s: weak %6.1f, false line %6.1f, empty place %6.1f dB against the strong tone" % (dB, n, q[1] - q[0], q[2] - q[0], q[3] - q[0]), flush=True)
        r.standby(); r.rx(); r.wr(0x8AC, 0x96); r.wr(0x89F, 4); L = list(range(-40, 1, 5)); a = []
        for dB in L: h.stop(); h.tx(F0 + F1, 34, np.full(4096, .95 * 10 ** (dB / 20), complex)); a.append(np.mean([line(adc_iq(r.adc(mode=1)), 1e6, F1 - D) for _ in range(3)]))
        h.stop(); fl = np.mean([line(adc_iq(r.adc(mode=1)), 1e6, F1 - D) for _ in range(3)]); r.wr(0x89F, 7); r.wr(0x8AC, 0x94); print("level dB:", L, "\nline dB: ", np.round(a, 1).tolist(), "| no tone %.1f" % fl)
