"""LoRa parameters outside the datasheet: bandwidth codes 0 to 15 (documented: 0 to 6, 8, 9, 10) at SF7, and SF 1 to 15 (documented 5 to 12) at 500 kHz. One packet of 4 bytes
each at -9 dBm, 921 MHz, the radio's own timeout at 150 ms. HackRF: time on air and occupied bandwidth (99 %). Registers 0x0580 to 0x08c0 are not written by hand."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
F = 921e6; LO = 920.4e6; FS = 4e6; NAME = {0: 7.81, 8: 10.42, 1: 15.63, 9: 20.83, 2: 31.25, 10: 41.67, 3: 62.5, 4: 125, 5: 250, 6: 500}
def one(r, h, sf, bw):
    r.tx_setup(F); r.x(0x8A, 1); r.x(0x8B, sf, bw, 1, 0); r.x(0x8C, 0, 8, 0, 4, 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, 1, 2, 3, 4); r.x(2, 3, 0xFF); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); o = {}
    t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.42 * FS), 24, 20))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x25, 0x80); time.sleep(.01); m = r.status(); time.sleep(.16); i = r.x(0x12, read=3).hex()[4:]; r.standby(); t.join(); z = o["z"]; n = np.arange(len(z)); z = z * np.exp(-2j * np.pi * (F - LO) / FS * n); p = np.convolve(np.abs(np.convolve(z, np.ones(3) / 3, "same")) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > 6 * np.percentile(p, 15))
    if len(on) < 1200: return "irq %s, mode %d: nothing on air" % (i, m >> 4 & 7)
    a, b = on[0], on[-1]; B = 4096; x = z[a:b]; k = max(1, len(x) // B); x = np.pad(x, (0, max(0, B - len(x))))[:k * B].reshape(k, B); S = (np.abs(np.fft.fftshift(np.fft.fft(x * np.hanning(B), axis=1), axes=1)) ** 2).mean(0); f = np.fft.fftshift(np.fft.fftfreq(B, 1 / FS)); q = z[:min(a - 2000, 400000) // B * B].reshape(-1, B); N = (np.abs(np.fft.fftshift(np.fft.fft(q * np.hanning(B), axis=1), axes=1)) ** 2).mean(0); S = np.clip(S - N, 0, None); S[np.abs(f + 6e5) < 2e4] = 0; S[S < S.max() / 100] = 0; c = np.cumsum(S) / S.sum(); lo, hi = f[np.searchsorted(c, .01)], f[np.searchsorted(c, .99)]; return "irq %s: on air %.2f ms, bandwidth %.0f kHz around %+.0f" % (i, (b - a) / FS * 1e3, (hi - lo) / 1e3, (hi + lo) / 2e3)
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000)
    for bw in (4, 5, 6, 7, 10, 11, 12, 13, 14, 15): print("SF7, code %2d (%s kHz): %s" % (bw, NAME.get(bw, "?"), one(r, h, 7, bw)), flush=True)
    for sf in (1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15): print("500 kHz, SF%d%s: %s" % (sf, "" if 5 <= sf <= 12 else " (not documented)", one(r, h, sf, 6)), flush=True)
    print("version %s status %02x" % (r.rd(0x320, 15), r.status()))
