"""Continuous one bit I/Q over USB: rate, losses, and phase continuity of a HackRF tone."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
F0 = 916e6
def continuity(z, fs, f0):
    n = np.arange(len(z)); F = np.fft.fft(z[:1 << 18]); f = np.fft.fftfreq(min(len(z), 1 << 18), 1 / fs); m = np.abs(f - f0) < 8e3; f1 = f[m][np.argmax(np.abs(F[m]))]
    B = 256; b = (z * np.exp(-2j * np.pi * f1 / fs * n))[:len(z) // B * B].reshape(-1, B).mean(1); ph = np.unwrap(np.angle(b)); dd = np.diff(ph, 2)
    return f1, np.abs(b).mean(), np.abs(dd).max(), dd.std()
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000)
        for name, bw, tone, sec in (("117 kHz", 0x0B, 23.3e3, 3), ("234 kHz", 0x0A, 43.3e3, 4), ("467 kHz", 0x09, 103.3e3, 10)):
            r.standby(); r.fsk(bw=bw); r.rx(); h.stop(); h.tx(F0 + tone, 25); step = r.STEP[bw]; fs = 16e6 / step; t = time.time()
            z, st = r.stream(int(fs * sec), step); t = time.time() - t; f1, a, mx, sd = continuity(z, fs, tone - 3.3e3)
            print("%s: %d samples at %.0f kSa/s in %.2f s | %s | tone at %+.2f kHz, level %.2f, phase step max %.2f rad sd %.3f | radio %02x" % (name, len(z), fs / 1e3, t, st, f1 / 1e3, a, mx, sd, r.status()), flush=True)
