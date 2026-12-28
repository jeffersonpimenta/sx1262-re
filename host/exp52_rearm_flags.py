"""Follow-up of exp51: which interrupts come again after the first FSK packet, and which restart makes the receiver take packets reliably?"""
import time
import numpy as np
from hackrf import HackRF
from sx import SX
from exp28_tx import F0
from exp50_fsk_rearm import setup, stats
NAMES = {1: "done", 2: "preamble", 3: "sync", 6: "crcerr", 9: "timeout"}
def irq(r):
    a, b = r.x(0x12, read=3)[2:], r.x(0x12, read=3)[2:]; return int.from_bytes(a, "big") if a == b else 0
with SX() as r, HackRF() as h:
    r.init(F0); r.cmd("f", 8000000); w = np.r_[np.load("../captures/fsk_packet.npy"), np.zeros(40000)]; per = len(w) / 4e6; h.tx(F0, 20, w); go = lambda: r.x(0x82, 0xFF, 0xFF, 0xFF)
    for k in range(3):
        setup(r); r.cmd("e", 1); go(); t = time.time(); ev = []
        while time.time() - t < .5:
            f = irq(r)
            if f: r.x(2, f >> 8, f & 255); ev.append("%.0f:%s" % ((time.time() - t) * 1e3, "+".join(v for b, v in NAMES.items() if f >> b & 1)))
        print("start %d, interrupts (ms:flags) %s | total %d | packets %s" % (k, " ".join(ev[:14]), len(ev), stats(r)[0]), flush=True)
    for name, act in (("SetRx", go), ("standby RC, SetRx", lambda: (r.standby(), go())), ("standby crystal, SetRx", lambda: (r.x(0x80, 1), go())), ("synthesizer, SetRx", lambda: (r.x(0xC1), go()))):
        for mode in ("every 60 ms", "after each packet"):
            setup(r); go(); t = time.time(); last = t; n = 0
            while time.time() - t < 1.5:
                f = irq(r); now = time.time()
                if f & 2: r.x(2, 3, 0xFF)
                if (mode[0] == "e" and now - last > .06) or (mode[0] == "a" and f & 2): act(); n += 1; last = now
            print("%-24s %-18s restarts %d, packets %d of %.0f" % (name, mode, n, stats(r)[0], (time.time() - t) / per), flush=True)
    h.stop()
