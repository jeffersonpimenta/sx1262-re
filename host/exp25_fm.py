"""Outside signal below the datasheet range: FM broadcast, 87.5 to 108 MHz, passive. Power in 117 kHz steps of 100 kHz by both receivers.
Control: the same comparison with the SX1262 list shifted by 0.3 to 5 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
F = np.arange(87.5e6, 108.05e6, 1e5); S = np.zeros((3, len(F))); H = np.zeros(len(F))
with SX() as r:
    r.init(916e6); r.cmd("f", 16000000); r.fsk(bw=0x0B); r.wr(0x8AC, 0x96)     # documented boosted gain
    for k in range(3):
        for i, f in enumerate(F):
            r.standby(); r.freq(f); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.002); d = r.capture(0x8BE, 1, 600)[0][:, 0]; S[k, i] = 10 * np.log10(np.mean(10 ** (d / -20.0)))
    best = F[np.argmax(S.mean(0))]; r.standby(); r.freq(best); r.x(0x82, 0xFF, 0xFF, 0xFF); time.sleep(.003); z, _ = r.stream(1 << 20, 64); np.save("../captures/exp25_iq.npy", z.astype(np.complex64))
with HackRF(fs=8e6, bw=7000000) as h:
    h.listen(90e6, 32, 30)
    for x in np.arange(90.05e6, 112e6, 4e6):
        h.freq(x); h.fresh(3); p = 0
        for _ in range(8): z = h.fresh(0); n = 2048; p = p + (np.abs(np.fft.fft(z[:len(z) // n * n].reshape(-1, n) * np.hanning(n))) ** 2).mean(0)
        q = x + np.fft.fftfreq(n, 1 / 8e6)
        for i in np.flatnonzero(np.abs(F - x) <= 2.05e6): m = (np.abs(q - F[i]) < 58e3) & (np.abs(q - x) > 8e3); H[i] = 10 * np.log10(p[m].mean())
s = S.mean(0); print("SX %.1f to %.1f dBm, repeatability %.2f dB; HackRF spread %.1f dB" % (s.min(), s.max(), S.std(0).mean(), np.ptp(H)))
c0 = np.corrcoef(s, H)[0, 1]; ctl = [np.corrcoef(np.roll(s, k), H)[0, 1] for k in list(range(-50, -2)) + list(range(3, 51))]
print("correlation %.2f; shifted lists: mean %.2f, max %.2f" % (c0, np.mean(ctl), max(ctl)))
pk = lambda v: [round(F[i] / 1e6, 1) for i in np.argsort(-v) if 0 < i < len(F) - 1 and v[i] >= max(v[i - 1], v[i + 1])][:12]
print("strongest SX    ", sorted(pk(s))); print("strongest HackRF", sorted(pk(H)))
z = np.load("../captures/exp25_iq.npy"); fs = 250e3; d = np.angle(z[1:] * np.conj(z[:-1])); n = 8192; P = (np.abs(np.fft.rfft(d[:len(d) // n * n].reshape(-1, n) * np.hanning(n))) ** 2).mean(0); q = np.fft.rfftfreq(n, 1 / fs)
a = lambda lo, hi: P[(q >= lo) & (q < hi)].mean(); m = np.abs(q - 19e3) < 60; print("FM demodulation at %.1f MHz: 19 kHz pilot %.1f dB over its surroundings, audio 0.1-15 kHz %.1f dB over 60-80 kHz" % (best / 1e6, 10 * np.log10(P[m].max() / a(17e3, 18.5e3)), 10 * np.log10(a(100, 15e3) / a(6e4, 8e4))))
