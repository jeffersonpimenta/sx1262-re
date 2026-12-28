"""QPSK, which the SX1262 cannot demodulate, received from its one bit I/Q stream. The HackRF repeats a known random block; amplifier off."""
import numpy as np
from hackrf import HackRF
from sx import SX
from exp17_quality import q as quality
F0 = 916e6; OFF = 3.3e3; NSYM = 1024; rng = np.random.default_rng(7); TX = rng.integers(0, 4, NSYM)
def rrc(sps, span=10, a=.35):
    t = np.arange(-span * sps, span * sps + 1) / sps; h = np.empty(len(t))
    for i, x in enumerate(t):
        if abs(x) < 1e-9: h[i] = 1 - a + 4 * a / np.pi
        elif abs(abs(4 * a * x) - 1) < 1e-9: h[i] = a / 2 ** .5 * ((1 + 2 / np.pi) * np.sin(np.pi / 4 / a) + (1 - 2 / np.pi) * np.cos(np.pi / 4 / a))
        else: h[i] = (np.sin(np.pi * x * (1 - a)) + 4 * a * x * np.cos(np.pi * x * (1 + a))) / (np.pi * x * (1 - (4 * a * x) ** 2))
    return h / np.sqrt((h ** 2).sum())
SYM = np.exp(1j * (np.pi / 4 + np.pi / 2 * TX))
def wave(sps):
    x = np.zeros(NSYM * sps, complex); x[::sps] = SYM; h = rrc(sps); w = np.fft.ifft(np.fft.fft(x) * np.fft.fft(np.roll(np.r_[h, np.zeros(len(x) - len(h))], -(len(h) // 2)))); return w / np.abs(w).max() * .95
def demod(z, sps):
    """bit errors, bits, EVM, offset. The known block gives frequency, timing and the phase quadrant of each block; inside a block the phase is tracked blind"""
    up = 16 // sps; P = NSYM * 16; R = np.conj(np.fft.fft(wave(16)))
    def block(i):
        x = z[i * NSYM * sps:(i + 1) * NSYM * sps]; X = np.fft.fft(x); h = len(X) // 2; Y = np.zeros(P, complex); Y[:h] = X[:h]; Y[-h:] = X[-h:]; return np.fft.ifft(Y) * up
    t = np.arange(P); fs = FS * up; nb = len(z) // (NSYM * sps); x = block(1); g = np.arange(-9e3, 9e3, fs / P / 2)
    c = [np.abs(np.fft.ifft(np.fft.fft(x * np.exp(-2j * np.pi * f / fs * t)) * R)).max() for f in g]; f1 = g[int(np.argmax(c))]
    err = bits = 0; ev = []; h = rrc(16); Hf = np.fft.fft(np.roll(np.r_[h, np.zeros(P - len(h))], -(len(h) // 2)))
    for i in range(nb):
        x = block(i) * np.exp(-2j * np.pi * f1 / fs * t); C = np.fft.ifft(np.fft.fft(x) * R); lag = int(np.argmax(np.abs(C))); s = np.roll(np.fft.ifft(np.fft.fft(x) * Hf), -lag)[::16]; seam = (-lag // 16) % NSYM
        s = s * np.exp(-1j * np.angle(C[lag])); s = np.roll(s, -seam); ref = np.roll(SYM, -seam); p4 = np.convolve(-s ** 4, np.ones(49), "same"); ph = np.unwrap(np.angle(p4)) / 4
        ph -= np.pi / 2 * np.round((ph - np.angle((s * np.conj(ref))[NSYM // 2 - 100:NSYM // 2 + 100].sum()))[NSYM // 2] / (np.pi / 2)); s = (s * np.exp(-1j * ph))[16:-16]; ref = ref[16:-16]; s /= np.sqrt((np.abs(s) ** 2).mean())
        err += int((s.real * ref.real < 0).sum() + (s.imag * ref.imag < 0).sum()); bits += 2 * len(s); ev.append((np.abs(s - ref) ** 2).mean())
    return err, bits, float(np.sqrt(np.median(ev))), f1
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); r.fsk(); r.rx(); h.tx(F0 + 63.3e3, 25); FS = 1e6
    z, st = r.stream(1 << 18); print("stream quality %.1f dB (short captures: 8.6)" % quality(z, FS, 60e3, 233e3)[1], st)
    for bw, rate, sps in ((9, 62500, 16), (9, 125000, 8), (9, 250000, 4)):
        r.standby(); r.fsk(bw=bw); r.rx(); step = r.STEP[bw]; FS = 16e6 / step; w = wave(int(4e6 / rate))
        for g in (25, 5, 0):
            h.stop(); h.tx(F0, g, w); z, st = r.stream(int(FS * 1.5), step); lv = -r.capture(0x8BE, 1, 500)[0].mean() / 2; e, b, ev, fo = demod(z, sps)
            print("QPSK %6.1f kBd, HackRF gain %2d, %.0f dBm: %6d bit errors in %d (%.1e), EVM %4.1f %%, offset %+.0f Hz" % (rate / 1e3, g, lv, e, b, e / b, 100 * ev, fo), flush=True)
    h.stop(); z, st = r.stream(int(FS * 1.5), step); e, b, ev, _ = demod(z, sps); print("control, HackRF off: %d errors in %d (%.2f)" % (e, b, e / b))
