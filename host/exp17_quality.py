"""Why is a strong tone noisy? Output gating bits of 0x0587 (is the TCXO supply on DIO3 disturbed?) against tone level."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp15_complex import F0
from exp16_bits import frame
def q(z, fs, f0, half):
    n = len(z); F = np.abs(np.fft.fft(z * np.hanning(n))) ** 2; f = np.fft.fftfreq(n, 1 / fs); m = np.abs(f - f0) < 8e3; k = np.flatnonzero(m)[np.argmax(F[m])]; t = np.abs(f - f[k]) < 3 * fs / n
    return f[k], 10 * np.log10(F[t].sum() / F[~t & (np.abs(f) < half)].sum())
if __name__ == "__main__":
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx()
        for g in (None, 0, 10, 20, 30, 40):
            h.stop()
            if g is not None: h.tx(F0 + 63.3e3, g)
            o = []
            for v in (0x04, 0x44, 0x84, 0xC4):
                s = []; D = []
                for _ in range(4):
                    d, f = r.logic(131072, 0x587, v); w, c, fs = frame(d, f); s.append(q(w[:, 0] + 1j * w[:, 1], fs, 60e3, 233e3)); D.append(q(w[:, 2] + 1j * w[:, 3], fs, 60e3, 233e3)[1])
                o.append("%02x: %6.1f kHz %5.1f dB (DIO1 %5.1f)" % (v, np.median([x[0] for x in s]) / 1e3, np.median([x[1] for x in s]), np.median(D)))
            x = r.capture(0x8BE, 4, 500)[0]; print("gain", g, "power reg %.1f dBm gain code %02x%02x |" % (-x[:, 0].mean() / 2, x[-1, 1], x[-1, 2]), " | ".join(o), flush=True)
