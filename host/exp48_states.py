"""Prediction from exp47: the counter 0x074d counts preambles not followed by the right sync word. With another sync word in the receiver (0x0740) it must rise by one
per replayed packet; with the right one by none. Then: time course of the state registers during a packet. Also: how often is a GetStats reply shifted by a byte?"""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp47_replay import listen, FILE
def runs(d, rate, top=26):
    j = np.r_[0, np.flatnonzero(np.diff(d.astype(int))) + 1, len(d)]; return [(int(d[a]), round((b - a) / rate * 1e3, 2)) for a, b in zip(j[:-1], j[1:])][:top]
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 16000000); y = np.load(FILE); w = np.r_[y, np.zeros(120000)]; per = len(w) / 4e6; h.tx(F0, 20, w); c = lambda: int.from_bytes(r.rd(0x74D, 2), "big"); r.lora(7, 4); sw = r.rd(0x740, 2); print("sync word register", sw.hex())
    for name, s in (("right", sw), ("wrong", bytes([0x34, 0x44])), ("right again", sw), ("wrong again", bytes([0x54, 0x74]))):
        listen(r); r.standby(); r.wr(0x740, *s); r.rx(); a = c(); t = time.time(); time.sleep(2); b = c(); dt = time.time() - t; irq = r.x(0x12, read=3).hex(); q = [r.x(0x10, read=7).hex() for _ in range(40)]; print("%-12s sync %s: counter +%d for %.1f packets | irq %s | GetStats replies %s" % (name, s.hex(), b - a, dt / per, irq, {k: q.count(k) for k in sorted(set(q))}), flush=True)
    listen(r); r.wr(0x740, *sw); r.rx(); print("course over one period of %.1f ms (packet 51.8 ms, symbol 1.024 ms): (value, ms)" % (per * 1e3))
    for a in (0x773, 0x709, 0x707, 0x74A):
        d, rate = r.capture(a, 1, 14000); d = d.reshape(-1).astype(np.uint8); g = runs(d, rate); print("  %03x" % a, g)
    for a in (0x795, 0x76E, 0x771): d, rate = r.capture(a, 1, 14000); d = d.reshape(-1).astype(np.uint8); k = int(rate * 2e-3); print("  %03x median per 2 ms" % a, [int(np.median(d[i:i + k])) for i in range(0, min(len(d), int(rate * .1)) - k, k)])
    h.stop()
