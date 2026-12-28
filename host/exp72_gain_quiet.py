"""exp70 again without the noise from the antenna: pin 38 = 0 isolates it (exp71: floor -114.5 instead of -97 dBm); enough of the HackRF signal still leaks in.
LoRa packets received near the limit for the four gain levels, interleaved. No SPI traffic while listening. SPI 8 MHz."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
V = [0x94, 0x95, 0x96, 0x97]; rng = np.random.default_rng(7); y = np.load(FILE); pw = lambda d: np.r_[y * 10 ** (d / 20), np.zeros(8000)]; per = (len(y) + 8000) / 4e6
def count(r, v, T): r.standby(); r.wr(0x8AC, v); listen(r); r.cmd("e", 0); r.standby(); r.x(0, 0, 0, 0, 0, 0, 0); r.x(0x82, 0xFF, 0xFF, 0xFF); t = time.time(); time.sleep(T); s = stats(r); return s[0], s[1] + s[2], (time.time() - t) / per
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); last = None
    for g, d in ((30, 0), (20, 0), (10, 0), (0, 0), (0, -6), (0, -12), (0, -18), (0, -24)):
        h.stop(); h.tx(F0, g, pw(d)); s = count(r, 0x94, .6); q = r.x(0x14, read=4); print("search gain %d %+d dB: %d good, %d bad of %.0f, snr %.1f dB, signal rssi %.0f dBm" % (g, d, *s, (q[3] - 256 * (q[3] > 127)) / 4, -q[4] / 2), flush=True)
        if s[0] < .7 * s[2]: last = (g, d); break
    if last:
        g, d0 = last
        for d in (d0 + 3, d0 + 1.5, d0):
            h.stop(); h.tx(F0, g if d <= 0 else g + 6, pw(d if d <= 0 else d - 6)); T = {v: np.zeros(3) for v in V}
            for _ in range(6):
                for v in rng.permutation(V): T[int(v)] += count(r, int(v), .45)
            print("level %+.1f dB: " % d + " | ".join("%02x: %d of %.0f (%.0f %%)" % (v, T[v][0], T[v][2], 100 * T[v][0] / T[v][2]) for v in V), flush=True)
    r.wr(0x8AC, 0x94); r.cmd("e", 1); h.stop()
