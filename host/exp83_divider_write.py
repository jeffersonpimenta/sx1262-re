"""Prediction: receive entered at 500 MHz, then 0x08dd = 00 (value the chip uses above 632 MHz) and the frequency word for 917.3 MHz, receives the tone there like a proper
entry; with 09 left as it is, no. The two fields one at a time show which one belongs to the receiver. And the reverse: entered at 917.3, field set to divide.
Only receive; values limited to 0 and 1 in each field; the register is restored each time."""
import time
import numpy as np
from hackrf import HackRF
from sx import SX, frf
FT = 917.3e6
def lev(r, f): r.wr(0x88B, *frf(f)); time.sleep(.002); return np.median([r.rd(0x8BE)[0] for _ in range(9)]) / -2
with SX() as r, HackRF() as h:
    r.init(915e6); r.cmd("f", 11428571); r.fsk(bw=0x09); h.tx(FT, 20, np.full(4096, .9, complex))
    for e in (500e6, 440e6, 600e6, 917.3e6):
        o = []
        for v in (0x09, 0x08, 0x01, 0x00):
            q = []
            for _ in range(3): r.standby(); r.freq(e); r.rx(); old = r.rd(0x8DD)[0]; r.wr(0x8DD, v); q.append((lev(r, FT), lev(r, FT + 1e6))); r.wr(0x8DD, old)
            q = np.median(q, 0); o.append("%02x: tone %.1f, beside %.1f" % (v, *q))
        print("entered at %.1f MHz (chip set %02x) | " % (e / 1e6, old) + " | ".join(o), flush=True)
    # where does the receiver listen when only the field is changed? word for f, field 1: expected f / 2 -> tone found at the word for 2 x 917.3 MHz
    for v, k in ((0x09, 2), (0x08, 2), (0x01, 2)):
        r.standby(); r.freq(600e6); r.rx(); r.wr(0x8DD, v); a = lev(r, FT * k / 2); w = round(FT * k * 2**25 / 32e6); ok = w < 2**32
        print("field %02x, word for %.1f MHz: %.1f dBm" % (v, FT * k / 2 / 1e6, a)); r.wr(0x8DD, 9)
    h.stop(); r.init(915e6); r.cmd("f", 8000000); r.fsk(); r.rx(); print("after reset: 08dd %s, status %02x, errors %04x" % (r.rd(0x8DD).hex(), r.status(), r.errors()))
