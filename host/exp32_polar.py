"""Polar output: speed of the register writes, amplitude steps, settling, and the power limit in the firmware."""
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0, FS, record, active, instf
F1 = 920.2e6
def go(r, h, f, code, rate, raw=None, lna=24, vga=20):
    r.tx_setup(F0); r.freq(F1)
    if raw is None: r.polar_load(f, code)
    else: r.upload(raw); r._n = len(raw) // 4
    z, st = record(h, lambda: r.polar_fire(rate), lna=lna, vga=vga); return z * np.exp(-2j * np.pi * (F1 - F0) / 1e6 * np.arange(len(z))), st
if __name__ == "__main__":
    with SX() as r, HackRF(fs=FS) as h:
        r.init(F0); r.cmd("f", 16000000)
        codes = [15, 0, 2, 4, 6, 8, 10, 12, 14, 15, 31, 15, 31, 15]; b = np.frombuffer(frf(F1), np.uint8)[1:]; raw = np.array([[c, *b] for c in codes for _ in range(100)], np.uint8).tobytes()
        z, st = go(r, h, None, None, 5e4, raw); a = active(z); p10 = 10 * np.log10((np.abs(z[:len(z) // 10000 * 10000].reshape(-1, 10000)) ** 2).mean(1)); print(st, "dBFS per 10 ms", np.round(p10).astype(int).tolist()); P = np.abs(z) ** 2; e = np.flatnonzero(np.convolve(P, np.ones(50) / 50, "same") > P[a[0] + 1000] / 4)[0]
        lv = [10 * np.log10(P[e + 300 + 2000 * i + 700:e + 300 + 2000 * i + 1700].mean()) for i in range(len(codes))]; print("limit test:", st, "\n   level against code 15:", " ".join("%d:%+.1f" % (c, x - lv[0]) for c, x in zip(codes, lv)))
        for rate in (100e3, 200e3, 250e3, 300e3, 400e3):
            n = int(rate * .02); t = np.arange(n) / rate; z, st = go(r, h, F1 + 50e3 * np.sin(2 * np.pi * 2e3 * t), 8, rate); a = active(z); f = instf(z, 8)[a[0] + 2000:a[0] + 18000]; f = f - f.mean(); S = np.abs(np.fft.rfft(f * np.hanning(len(f)))) ** 2; q = np.fft.rfftfreq(len(f), 1e-6); m = np.abs(q - 2e3) < 200; au = (q > 300) & (q < 15e3) & ~m
            print("sine FM at %.0f k/s: %s | distortion and noise %.1f dB" % (rate / 1e3, st, 10 * np.log10(S[au].sum() / S[m].sum())), flush=True)
        rate = 1e5; c = np.tile(np.repeat([15, 3], 5), 300); z, st = go(r, h, np.full(len(c), F1), c, rate); a = active(z); x = np.abs(z[a[0] + 2000:a[1] - 1000]); k = len(x) // 100 * 100; m = np.median(x[:k].reshape(-1, 100), 0); m = np.roll(m, -int(np.argmax(np.diff(np.r_[m, m[0]])))); print("amplitude square wave 15/3 every 50 us:", st, "\n   mean cycle, dB per 4 us:", np.round(20 * np.log10(m[::4] / m.max()), 1).tolist())
        y = z[a[0] + 2000:a[1] - 1000]; ph = np.unwrap(np.angle(y)); ph -= np.polyval(np.polyfit(np.arange(len(ph)), ph, 1), np.arange(len(ph))); hi = np.abs(y) > np.sqrt(np.median(np.abs(y)) * np.abs(y).max()) ; med = np.median(np.abs(y)); print("   phase, strong minus weak: %.1f degrees" % np.degrees(np.median(ph[np.abs(y) > med]) - np.median(ph[np.abs(y) < med])))
