"""exp49 counted one FSK packet where about 20 were played. Does continuous receive stop after the first packet? Count over time, for three gaps, reading nothing else
meanwhile, and again while registers are read. Then the course of candidate state registers, captured right after entering receive."""
import time, re
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
MSG = bytes((37 * i + 11) & 255 for i in range(64)); SYNC = bytes.fromhex("2dd4a55a")
def setup(r): r.standby(); r.fsk(50000, 25000, 0x0A); r.x(0x8C, 0, 64, 0x05, 32, 0, 0, len(MSG), 1, 0); r.wr(0x6C0, *SYNC); r.x(8, 3, 0xFF, 0, 0, 0, 0, 0, 0); r.x(2, 3, 0xFF); r.x(0, 0, 0, 0, 0, 0, 0)
def stats(r):
    """two equal replies in a row, because some are shifted"""
    while True:
        a, b = (r.x(0x10, read=7)[2:] for _ in range(2))
        if a == b: return [int.from_bytes(a[i:i + 2], "big") for i in (0, 2, 4)]
def runs(d, rate, top=16): j = np.r_[0, np.flatnonzero(np.diff(d.astype(int))) + 1, len(d)]; return [(int(d[a]), round(float((b - a) / rate * 1e3), 2)) for a, b in zip(j[:-1], j[1:])][:top]
if __name__ == "__main__":
    y = np.load("../captures/fsk_packet.npy")
    with SX() as r, HackRF() as h:
        r.init(F0); r.cmd("f", 8000000)
        for gap in (10, 30, 100):
            h.stop(); w = np.r_[y, np.zeros(gap * 4000)]; per = len(w) / 4e6; h.tx(F0, 20, w)
            for busy in (0, 1):
                setup(r); r.rx(); t = time.time(); o = []
                for _ in range(4):
                    e = time.time() + .4
                    while time.time() < e: r.rd(0x580, 0x340) if busy else time.sleep(.02)
                    o.append("%d of %.0f" % (stats(r)[0], (time.time() - t) / per))
                print("gap %3d ms, %s: packets %s" % (gap, "reading registers" if busy else "quiet", ", ".join(o)), "status %02x" % r.status(), flush=True)
        w = np.r_[y, np.zeros(40000)]; h.stop(); h.tx(F0, 20, w)
        for a in (0x58B, 0x5A1, 0x6B0, 0x6B1, 0x6B2, 0x6B3, 0x6C8, 0x6C9, 0x6CA, 0x6CB, 0x803, 0x8BF, 0x8C0): setup(r); r.rx(); d, rate = r.capture(a, 1, 8000); d = d.reshape(-1).astype(np.uint8); g = runs(d, rate); print("  %03x %d changes in %.0f ms: %s" % (a, np.count_nonzero(np.diff(d.astype(int))), len(d) / rate * 1e3, g[:10]))
        h.stop()
