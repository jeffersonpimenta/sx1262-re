"""How fast can the frequency registers be written, and how good is the result? Sine FM and software LoRa chirps (SF7, 125 kHz) from the SX1262 at
its lowest power, measured by the HackRF. Fewer bytes: only the lower 3 or 2 of 0x088b-0x088e, within one value of the upper bytes."""
import sys
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0, FS, record, active, instf
FC = 919.9e6 + 0; CARRIER = round(F0 * 2**25 / 32e6)
def low(x, k): b = np.frombuffer(x, np.uint8).reshape(-1, 4); assert len(np.unique(b[:, :4 - k], axis=0)) == 1, "upper bytes change"; return b[:, 4 - k:].tobytes()
def best_phase_fit(z, model, off, span=1500):
    """residual phase against the model after the best delay, constant and slope (offset); model: phase at 1 MSa/s"""
    r = []; N = len(model)
    ref = np.exp(1j * model); c = np.abs(np.fft.ifft(np.fft.fft(z[:N + span], N + span) * np.conj(np.fft.fft(ref, N + span)))); d = int(np.argmax(c[:span])); e = np.unwrap(np.angle(z[d:d + N] * np.conj(ref))); t = np.arange(N); e = e - np.polyval(np.polyfit(t, e, 1), t); return d, e.std(), c[d] / N / np.abs(z[d:d + N]).mean()
if __name__ == "__main__":
    F1 = 920.2e6   # all of +/-150 kHz around it shares the upper byte
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000)
        def send(dev, rate, k):
            f = frf(F1 + dev); r.tx_setup(F0); r.freq(F1); b = low(f, k); r.upload(b); z, st = record(h, lambda: r.fire(0x88B + 4 - k, k, len(f) // 4, rate)); z = z * np.exp(-2j * np.pi * (F1 - F0) / 1e6 * np.arange(len(z))); return z, st
        for k in (4, 3):
            for rate in (100e3, 150e3, 200e3, 250e3):
                n = int(rate * .03); fm = 2e3; dev = 50e3 * np.sin(2 * np.pi * fm / rate * np.arange(n)); z, st = send(dev, rate, k); a = active(z)
                if not a: print(k, rate, "not seen", st); continue
                f = instf(z, 8)[a[0] + 2000:a[0] + 26000]; f = f - f.mean(); t = np.arange(len(f)); S = np.fft.rfft(f * np.hanning(len(f))); q = np.fft.rfftfreq(len(f), 1e-6); P = np.abs(S) ** 2; m = np.abs(q - fm) < 150
                g = q[m][np.argmax(P[m])]; amp = 2 * np.abs((f * np.hanning(len(f)) * np.exp(-2j * np.pi * g * t * 1e-6)).sum()) / np.hanning(len(f)).sum(); audio = (q > 200) & (q < 15e3) & ~m
                print("sine, %d bytes at %.0f k/s: %s | deviation %.1f kHz of 50, tone %.0f Hz, distortion and noise to 15 kHz %.1f dB" % (k, rate / 1e3, st.split(" status")[0], amp / 1e3, g, 10 * np.log10(P[audio].sum() / P[m].sum())), flush=True)
        rng = np.random.default_rng(3); sym = np.r_[0, 0, 0, 0, rng.integers(0, 128, 16)]
        for rate in (125e3, 200e3, 250e3):
            t = (np.arange(int(rate * len(sym) * 1.024e-3)) + .5) / rate; i = np.minimum((t / 1.024e-3).astype(int), len(sym) - 1); dev = ((sym[i] / 128 + (t - i * 1.024e-3) / 1.024e-3) % 1 - .5) * 125e3; z, st = send(dev, rate, 3); a = active(z)
            T = np.arange(int(len(sym) * 1024)) * 1e-6; j = np.minimum((T / 1.024e-3).astype(int), len(sym) - 1); D = ((sym[j] / 128 + (T - j * 1.024e-3) / 1.024e-3) % 1 - .5) * 125e3; x = z[a[0]:a[1]]; x = x * np.exp(-2j * np.pi * 4067e-6 * np.arange(len(x)))
            up = np.exp(-1j * 2 * np.pi * np.cumsum(((T[:1024] / 1.024e-3) - .5) * 125e3) * 1e-6); bestd = None
            for d in range(0, 1200, 4):
                y = x[d:d + 1024 * len(sym)]
                if len(y) < 1024 * len(sym): break
                Y = np.abs(np.fft.fft(y.reshape(-1, 1024) * up, axis=1)); e = Y[:, :128] + Y[:, -128:]; s = e[:4, 0].sum()
                if bestd is None or s > bestd[0]: bestd = (s, d, e)
            got = bestd[2].argmax(1); df = (got - sym + 64) % 128 - 64; print("LoRa chirps at %.0f k/s: %s | symbols wrong %d of %d, off by more than one bin %d" % (rate / 1e3, st.split(" status")[0], (df != 0).sum(), len(sym), (np.abs(df) > 1).sum()))
