"""Scale of the known frequency error register 0x076b (20 bits) at 125, 250 and 500 kHz, against offsets set with the HackRF, and the levels 0x076f and 0x0772 against RssiPkt.
RadioLib: Hz = 1.55 * value / (1600 / bandwidth in kHz). exp97 gave 8.388 counts per Hz at 125 kHz, which is 2^23 / 10^6. The packets are sent by the radio itself (-9 dBm, 921 MHz)."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import MSG
F = 921e6; LO = 920.2e6; FS = 4e6; rng = np.random.default_rng(24)
def setp(r, sf, bw): r.x(0x8A, 1); r.x(0x8B, sf, bw, 1, 0); r.x(0x8C, 0, 12, 0, len(MSG), 1, 0)
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000)
    for sf, bw, k in ((7, 4, 125), (8, 5, 250), (9, 6, 500)):
        r.tx_setup(F); setp(r, sf, bw); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.42 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.15); r.standby(); t.join(); z = o["z"]; Z = np.fft.fft(z); f = np.fft.fftfreq(len(z), 1 / FS); Z[np.abs(f - 8e5) > k * 600 + 2e4] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); y = z[max(0, on[0] - 800):on[-1] + 800]; y = y * .9 / np.abs(y).max(); n = np.arange(len(y)) / FS
        r.standby(); setp(r, sf, bw); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.rx(); L = []; a = time.time()
        while time.time() - a < 12:
            off, g = rng.integers(-15, 16) * k / 125 * 1e3, int(rng.integers(0, 14)) * 2; h.tx(LO, g, np.r_[y * np.exp(2j * np.pi * off * n), np.zeros(60000)]); r.x(2, 3, 0xFF); e = time.time() + .3; c = 0
            while time.time() < e and c < 2:
                i = r.x(0x12, read=3)
                if i[3] & 2:
                    c += 1; b = r.rd(0x76B, 8); s = r.x(0x14, read=4); r.x(2, 3, 0xFF)
                    if c == 2 and not i[3] & 0x40: v = (b[0] & 15) << 16 | b[1] << 8 | b[2]; L.append((off, g, v - 2**20 * (v >> 19), b[4], b[7], -s[2] / 2, -s[4] / 2))
            h.stop()
        L = np.array(L, float); q = np.polyfit(L[:, 0], L[:, 2], 1); res = L[:, 2] - np.polyval(q, L[:, 0])
        print("SF%d %d kHz: %d packets, %.4f counts per Hz = %.6f Hz per count (RadioLib %.6f), rest %.0f Hz rms" % (sf, k, len(L), q[0], -1 / q[0], 1.55 * k / 1600, res.std() / abs(q[0])))
        for nm, c in (("0x076f", 3), ("0x0772", 4)): w = np.polyfit(L[:, 5], L[:, c], 1); d = L[:, c] - np.polyval(w, L[:, 5]); print("   %s = %.3f * RssiPkt %+.1f, rest %.2f rms, worst %.1f | RssiPkt %.1f to %.1f" % (nm, *w, d.std(), np.abs(d).max(), L[:, 5].min(), L[:, 5].max()), flush=True)
