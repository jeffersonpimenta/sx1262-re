"""Does the fourth gain level (0x08ac low bits 3, above the documented boosted 0x96) help ordinary LoRa reception? Packets received by the chip (SF7, 125 kHz)
near the limit, the four levels interleaved in random order. SPI 8 MHz."""
import sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, stats, FILE
V = [0x94, 0x95, 0x96, 0x97]; rng = np.random.default_rng(6); y = np.load(FILE); pw = lambda d: np.r_[y * d, np.zeros(8000)]; per = (len(y) + 8000) / 4e6
def count(r, v, T): r.standby(); r.wr(0x8AC, v); listen(r); t = time.time(); time.sleep(T); s = stats(r); return s[0], s[1] + s[2], (time.time() - t) / per
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); find = []
    for dB in (0, -10, -16, -20, -24, -28, -32, -36):
        h.stop(); h.tx(F0, 0, pw(10 ** (dB / 20))); s = count(r, 0x94, .8); q = r.x(0x14, read=4); find.append((dB, s[0] / s[2])); print("search %d dB: %d good, %d bad of %.0f, rssi %.0f dBm snr %.1f" % (dB, *s, -q[2] / 2, (q[3] - 256 * (q[3] > 127)) / 4), flush=True)
        if s[0] == 0: break
    low = [d for d, a in find if a < .85]; lv = low[0] if low else find[-1][0]
    for d in (lv, lv - 2, lv + 2):
        h.stop(); h.tx(F0, 0, pw(10 ** (d / 20))); T = {v: np.zeros(3) for v in V}
        for _ in range(5):
            for v in rng.permutation(V): T[int(v)] += count(r, int(v), .5)
        print("level %d dB: " % d + " | ".join("%02x: %d good, %d bad of %.0f (%.0f %%)" % (v, *T[v], 100 * T[v][0] / T[v][2]) for v in V), flush=True)
    r.wr(0x8AC, 0x94); h.stop()
