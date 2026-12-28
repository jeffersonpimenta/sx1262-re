"""Where is the received LoRa header (length, coding rate, CRC flag) while the packet is still arriving? Seven kinds of packets, sent by the radio itself (-9 dBm, 921 MHz) and played
back. 0x0580 to 0x08bf is read (never written) 11 ms after the start of the payload, during state 5. Wanted: bytes that are constant for one kind and equal to the length, or
that separate coding rate or CRC. The receiver is set to a different length (255), rate and CRC than any packet."""
import threading, time
import numpy as np
from hackrf import HackRF
from sx import SX
F = 921e6; LO = 920.2e6; FS = 4e6; K = [(20, 1, 1), (27, 1, 1), (33, 1, 1), (20, 2, 1), (20, 4, 1), (20, 1, 0), (27, 4, 0)]; rng = np.random.default_rng(25); A0 = 0x580; NB = 0x340; R = {}
with SX() as r, HackRF(fs=FS) as h:
    r.init(F); r.cmd("f", 8000000); W = []
    for n, cr, crc in K:
        r.tx_setup(F); r.x(0x8A, 1); r.x(0x8B, 7, 4, cr, 0); r.x(0x8C, 0, 8, 0, n, crc, 0); r.x(0x95, 2, 2, 0, 1); r.x(0x8E, 0xF7, 4); r.x(0x8F, 0, 0); r.x(0x0E, 0, *rng.integers(0, 256, n).tolist()); o = {}
        t = threading.Thread(target=lambda: o.update(z=h.rx(LO, int(.4 * FS), 24, 24))); t.start(); time.sleep(.25); r.x(0x83, 0, 0x28, 0); time.sleep(.13); r.standby(); t.join(); z = o["z"]; Z = np.fft.fft(z); f = np.fft.fftfreq(len(z), 1 / FS); Z[np.abs(f - 8e5) > 1e5] = 0; z = np.fft.ifft(Z); p = np.convolve(np.abs(z) ** 2, np.ones(400) / 400, "same"); on = np.flatnonzero(p > .25 * np.percentile(p, 95)); y = z[max(0, on[0] - 800):on[-1] + 800]; W.append(np.r_[y * .9 / np.abs(y).max(), np.zeros(80000)])
    r.standby(); r.x(0x8A, 1); r.x(0x8B, 7, 4, 3, 0); r.x(0x8C, 0, 8, 0, 255, 0, 0); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.rx()
    for j in range(len(K)):
        h.tx(LO, 24, W[j]); time.sleep(.15); L = []; a = time.time()
        while time.time() - a < 3.5 and len(L) < 14:
            while r.rd(0x773)[0] == 5 and time.time() - a < 3.5: pass
            while r.rd(0x773)[0] != 5 and time.time() - a < 3.5: pass
            t0 = time.perf_counter()
            while time.perf_counter() - t0 < .011: pass
            b = b"".join(r.rd(A0 + i, 208) for i in range(0, NB, 208))
            if r.rd(0x773)[0] == 5: L.append(list(b))
        h.stop(); R[j] = np.array(L); print(K[j], "%d snapshots" % len(L), flush=True)
C = {j: v[0] for j, v in R.items()}; same = np.all([(np.mean(v == np.median(v, 0), 0) > .8) for v in R.values()], 0); M = np.array([np.median(v, 0) for v in R.values()]).astype(int); vary = np.flatnonzero(same & (M.std(0) > 0))
for i in vary: print("%03x %s%s" % (A0 + i, " ".join("%02x" % x for x in M[:, i]), "  <- length" if all(M[j, i] == K[j][0] for j in range(len(K))) else ""))
