"""Is there a register bit that re-arms the deaf FSK receiver (exp52) without leaving receive? In the deaf state flip and restore each writable bit of the FSK and gain
control blocks, then see whether a packet comes within two periods. Candidates are repeated 12 times against a control without a flip. SPI at 8 MHz."""
import sys, time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup
REGS = [a for a in list(range(0x680, 0x6C0)) + list(range(0x6C8, 0x6E8)) + list(range(0x890, 0x8A8))]
def irq(r): return int.from_bytes(r.x(0x12, read=3)[2:], "big")
def fresh(r):
    """a new receive that has taken its first packet"""
    setup(r); r.rx(); t = time.time()
    while time.time() - t < .2 and not irq(r) & 2: pass
    r.x(2, 3, 0xFF)
def comes(r, wait):
    r.x(2, 3, 0xFF); t = time.time()
    while time.time() - t < wait:
        if irq(r) & 2: return True
    return False
def flip(r, a, k): v = r.rd(a)[0]; r.wr(a, v ^ 1 << k); ok = r.rd(a)[0] != v; r.wr(a, v); return ok
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load("../captures/fsk_packet.npy"), np.zeros(40000)]; per = len(w) / 4e6; h.tx(F0, 20, w); fresh(r); hit = []; n = 0; t0 = time.time(); lost = 0
    for a in REGS:
        for k in range(8):
            if not flip(r, a, k): continue
            n += 1
            if comes(r, 2 * per): hit.append((a, k))
            if r.status() >> 4 & 7 != 5: lost += 1; fresh(r)
        if time.time() - t0 > 38: print("stopped at %03x for time" % a); break
    print("%d writable bits tried in %.0f s, receive lost %d times, a packet followed for %d: %s" % (n, time.time() - t0, lost, len(hit), " ".join("%03x.%d" % q for q in hit)), flush=True)
    for q in [None] + hit[:12]:
        c = 0
        for _ in range(12):
            if q: flip(r, *q)
            c += comes(r, 1.5 * per)
            if r.status() >> 4 & 7 != 5: fresh(r)
        print("control      " if q is None else "%03x bit %d    " % q, "packet after the flip: %d of 12" % c, flush=True)
    h.stop()
