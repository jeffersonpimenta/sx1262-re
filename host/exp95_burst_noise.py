"""Are coding rates 5, 6, 7 (exp94) a long interleaver? Then they survive a burst of interference that kills the normal rate of similar length. The recorded packet is played
back with one block of n symbols replaced by noise at a random place in the payload (32 random places in one long loop, or as many as fit). SF7, 125 kHz, 32 bytes. Packets with right CRC."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
MSG = bytes(range(65, 97)); F = 921e6; LO = 920.3e6; FS = 4e6; SY = 4096; rng = np.random.default_rng(21)
def setp(r, cr): r.x(0x8A, 1); r.x(0x8B, 7, 4, cr, 0); r.x(0x8C, 0, 8, 0, len(MSG), 1, 0)
def stats(r): x = r.x(0x10, read=7); return [int.from_bytes(x[2 + 2 * i:4 + 2 * i], "big") for i in range(3)]
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000); W = {}
    for cr in (0, 1, 5, 2, 6, 4, 7):
        r.tx_setup(F); setp(r, cr); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *MSG); r.x(8, 2, 1, 0, 0, 0, 0, 0, 0); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.42 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.15); r.standby(); t.join(); z = o["z"]; N = len(z); Z = np.fft.fft(z); f = np.fft.fftfreq(N, 1 / FS); Z[(f < 5.5e5) | (f > 8.5e5)] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); y = z[max(0, on[0] - 800):on[-1] + 800]; W[cr] = y / np.abs(y).max() * .5
    print("coding rate | burst of 0, 1, 2, 3, 4, 6 symbols: packets right of those sent")
    for cr, y in W.items():
        o = []
        for nb in (0, 1, 2, 3, 4, 6):
            c = []
            for _ in range(10):
                q = y.copy(); a = int(rng.uniform(21, len(y) / SY - 1.5 - nb) * SY)
                if nb: b = rng.normal(size=nb * SY) + 1j * rng.normal(size=nb * SY); B = np.fft.fft(b); g = np.fft.fftfreq(len(b), 1 / FS); B[np.abs(g - 7e5) > 8e4] = 0; b = np.fft.ifft(B); q[a:a + nb * SY] = b / np.abs(b).std() * .2
                c += [q, np.zeros(40000)]
            w = np.concatenate(c); h.tx(LO, 24, w); r.standby(); setp(r, 1); r.x(0, 0, 0, 0, 0, 0, 0); r.rx(); a = time.time(); time.sleep(len(w) / FS - .01); s = stats(r); h.stop(); o.append("%d/%d" % (s[0], sum(s)))
        print("%d | %s" % (cr, "  ".join(o)), flush=True)
