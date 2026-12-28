"""End to end: a LoRa packet that the SX1262 itself sent with a jump of +400 kHz (exp86) is recorded raw by the HackRF, played back, and received by the SX1262 with
the jump written at varied times. Control: no jump written. Payload compared byte by byte."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
from exp28_tx import F0
from exp47_replay import MSG, listen
LO = 919.3e6; J = 4e5; rng = np.random.default_rng(16)
with SX() as r, HackRF(fs=4e6) as h:
    r.init(F0); r.cmd("f", 8000000); r.tx_setup(F0); r.lora(7, 4); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); o = {}
    t = threading.Thread(target=lambda: o.update(z=h.rx(LO, 2400000, 24, 20))); t.start(); time.sleep(.28); r.x(0x83, 0, 0x25, 0x80); time.sleep(.028); r.wr(0x88B, *frf(F0 + J)); time.sleep(.12); r.standby(); t.join()
    z = o["z"]; N = len(z); Z = np.fft.fft(z); f = np.fft.fftfreq(N, 1 / 4e6); Z[(f < 6e5) | (f > 1.2e6)] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 97)); y = z[on[0] - 800:on[-1] + 800]; y *= .9 / np.abs(y).max(); print("recorded packet %.1f ms" % (len(y) / 4e3)); h.tx(LO, 26, np.r_[y, np.zeros(80000)])
    for write in (False, True):
        L = []; listen(r); t0 = time.time()
        while time.time() - t0 < (6 if not write else 24):
            w = rng.uniform(8e-3, 26e-3); r.wr(0x88B, *frf(F0)); r.x(2, 3, 0xFF); e = time.time() + .3
            while r.rd(0x773)[0] == 5 and time.time() < e: pass
            while r.rd(0x773)[0] != 5 and time.time() < e: pass
            a = time.perf_counter()
            if write:
                while time.perf_counter() - a < w: pass
                r.wr(0x88B, *frf(F0 + J))
            e = time.time() + .08; g = 0
            while time.time() < e and not g & 2: g = r.x(0x12, read=3)[3]
            if g & 2: b = r.x(0x13, read=3); L.append((w * 1e3, not g & 0x40 and r.x(0x1E, b[3], read=1 + len(MSG))[-len(MSG):] == MSG))
        L = np.array(L, float).reshape(-1, 2)
        if not write: print("no jump written: %d of %d right" % (L[:, 1].sum(), len(L)))
        else: print("jump written after (ms: right/all): " + "  ".join("%d-%d: %d/%d" % (a, a + 2, L[(L[:, 0] >= a) & (L[:, 0] < a + 2), 1].sum(), ((L[:, 0] >= a) & (L[:, 0] < a + 2)).sum()) for a in range(8, 26, 2)))
    h.stop()
