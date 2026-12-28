"""The price of 0x08ac = 97: are packets lost with strong signals, or next to a strong tone (+500 kHz, 25 dB stronger)? Antenna connected, 0x94, 0x96, 0x97 in random order."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
V = [0x94, 0x96, 0x97]; rng = np.random.default_rng(13); y = np.load(FILE); w = np.r_[y, np.zeros(8000)]; w = w[:len(w) // 8 * 8]; per = len(w) / 4e6; tone = np.exp(2j * np.pi * 5e5 / 4e6 * np.arange(len(w)))
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); listen(r)
    for name, g, x in (("strong, gain 20", 20, w), ("stronger, gain 40", 40, w), ("tone beside, gain 30", 30, .05 * w + .9 * tone), ("tone beside, gain 40", 40, .05 * w + .9 * tone), ("tone beside, weaker packets, gain 40", 40, .012 * w + .9 * tone)):
        h.stop(); h.tx(F0, g, x); T = {v: [0, 0] for v in V}; q = {}
        for _ in range(3):
            for v in rng.permutation(V): v = int(v); r.standby(); r.wr(0x8AC, v); r.x(0, 0, 0, 0, 0, 0, 0); r.x(0x82, 0xFF, 0xFF, 0xFF); t = time.time(); time.sleep(.5); s = stats(r)[0]; n = int((time.time() - t) / per); T[v][0] += min(s, n); T[v][1] += n; q[v] = -r.x(0x14, read=4)[2] / 2
        print("%-38s " % name + " | ".join("%02x: %d of %d, rssi %.0f" % (v, *T[v], q[v]) for v in V), flush=True)
    r.wr(0x8AC, 0x94); h.stop()
