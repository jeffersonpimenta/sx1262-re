"""Bandwidth code 7 (exp92: 500 kHz wide, symbol time of 250 kHz). A packet sent with code 7 is recorded by the HackRF and played back: which receiver settings take it?
Controls: packets with codes 5 and 6 to all three settings. SF9, 16 bytes, -9 dBm, 921 MHz."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp47_replay import MSG
F = 921e6; LO = 920.2e6; FS = 4e6
def setp(r, sf, bw): r.x(0x8A, 1); r.x(0x8B, sf, bw, 1, 0); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0)
def stats(r): x = r.x(0x10, read=7); return [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)]
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000); W = {}
    for sf, bw in ((9, 5), (9, 6), (9, 7), (10, 6)):
        r.tx_setup(F); setp(r, sf, bw); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.45 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.18); i = r.x(0x12, read=3).hex()[4:]; r.standby(); t.join(); z = o["z"]; N = len(z); Z = np.fft.fft(z); f = np.fft.fftfreq(N, 1 / FS); Z[(f < 4.5e5) | (f > 1.15e6)] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); y = z[max(0, on[0] - 800):on[-1] + 800]; W[sf, bw] = y * .9 / np.abs(y).max(); print("recorded SF%d code %d: %.1f ms, irq %s" % (sf, bw, len(y) / 4e3, i), flush=True)
    for tx, y in W.items():
        h.stop(); w = np.r_[y, np.zeros(60000)]; h.tx(LO, 26, w); o = []
        for rx in ((9, 5), (9, 6), (9, 7), (10, 5), (10, 6), (10, 7)):
            r.standby(); setp(r, *rx); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(0, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.rx(); t = time.time(); time.sleep(.85); s = stats(r); n = (time.time() - t) / (len(w) / FS); b = r.x(0x13, read=3); ok = r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):] == MSG; o.append("SF%d/%d: %d ok %d bad%s" % (*rx, s[0], s[1] + s[2], " payload right" if ok and s[0] else ""))
        print("sent SF%d code %d (about %d) -> " % (*tx, n) + " | ".join(o), flush=True)
    h.stop()
