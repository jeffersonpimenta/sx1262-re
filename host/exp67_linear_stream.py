"""Continuous linear I/Q at 250 kSa/s: loss, load, phase continuity over 2 s, and the two tone test of exp65. Receive only."""
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
def top(z, fs, n=5): w = np.blackman(len(z)); F = np.fft.fft(z * w) / w.sum(); f = np.fft.fftfreq(len(z), 1 / fs); o = []; P = np.abs(F); [(o.append((round(f[k] / 1e3, 2), round(20 * np.log10(P[k] + 1e-12), 1))), P.__setitem__(np.abs(f - f[k]) < 800, 0)) for _ in range(n) for k in [P.argmax()]]; return o
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); r.fsk(); r.x(8, 0, 0, 0, 0, 0, 0, 0, 0); r.rx(); r.wr(0x8AC, 0x96); r.wr(0x89F, 4)
    z, st = r.linear(20000); print("no tone:", st, "| rms %.4f |" % np.sqrt((np.abs(z) ** 2).mean()), top(z[1000:], 25e4, 3), flush=True)
    h.tx(F0 + 40e3, 30, np.full(4096, .9, complex)); z, st = r.linear(2500000); print("tone +40 kHz, 10 s:", st, "| rms %.4f |" % np.sqrt((np.abs(z) ** 2).mean()), top(z[1000:], 25e4, 3))
    y = z[1000:]; k = len(y) // 500 * 500; f = top(y, 25e4, 1)[0][0] * 1e3; b = (y * np.exp(-2j * np.pi * f / 25e4 * np.arange(len(y))))[:k].reshape(-1, 500).mean(1); p = np.unwrap(np.angle(b)); t = np.arange(len(p)); e = np.degrees(p - np.polyval(np.polyfit(t, p, 3), t)); print("phase per 2 ms after a slow drift fit: %.2f deg rms, largest step %.1f" % (e.std(), np.abs(np.diff(e)).max()))
    t = np.arange(160000) / 4e6; h.stop(); h.tx(F0, 34, .85 * np.exp(2j * np.pi * 40e3 * t) + .085 * np.exp(2j * np.pi * 65e3 * t)); z, st = r.linear(50000); print("tones +40 and +65 kHz (-20 dB):", top(z[1000:], 25e4, 6), st)
    r.wr(0x89F, 7); r.wr(0x8AC, 0x94); h.stop(); print("status %02x" % r.status())
